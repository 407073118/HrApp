"""聊天流式接口测试。"""

import json
from collections.abc import AsyncIterator
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.rate_limit import InMemoryRateLimiter
from app.modules.audit.model import AuditLog
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.models import ChatMessage, ChatSession
from app.modules.chat.providers import (
    ChatProvider,
    ChatProviderCitation,
    ChatProviderEvent,
    ChatProviderRequest,
    OpenAICompatibleChatProvider,
    get_chat_provider,
)
from app.modules.documents.service import DocumentService
from app.modules.models.credentials import ModelCredentialCipher
from app.modules.models.schemas import ModelConfigCreate, ModelConfigRead, ModelConfigUpdate
from app.modules.models.service import ModelConfigService


class FakeChatProvider(ChatProvider):
    """用于测试 provider 注入和流式事件的假实现。"""

    async def stream_response(
        self, request: ChatProviderRequest
    ) -> AsyncIterator[ChatProviderEvent]:
        assert request.citations
        yield ChatProviderEvent(
            type="delta",
            delta="基于研报内容，",
        )
        yield ChatProviderEvent(
            type="citation",
            citation=ChatProviderCitation(
                document_id=request.citations[0].document_id,
                chunk_id=request.citations[0].chunk_id,
                document_title=request.citations[0].document_title,
                snippet=request.citations[0].snippet,
                page_number=request.citations[0].page_number,
                section_path=request.citations[0].section_path,
                start_offset=request.citations[0].start_offset,
                end_offset=request.citations[0].end_offset,
            ),
        )
        yield ChatProviderEvent(
            type="delta",
            delta="景气度正在修复。",
        )


class CapturingChatProvider(ChatProvider):
    """记录最后一次模型请求，用于验证高密内容出境闸门。"""

    def __init__(self) -> None:
        self.last_request: ChatProviderRequest | None = None

    async def stream_response(
        self,
        request: ChatProviderRequest,
    ) -> AsyncIterator[ChatProviderEvent]:
        self.last_request = request
        yield ChatProviderEvent(type="delta", delta="引用不足，无法确认。")


class PartialFailingProvider(ChatProvider):
    """输出部分文本后异常，用于验证中断恢复。"""

    async def stream_response(
        self,
        request: ChatProviderRequest,
    ) -> AsyncIterator[ChatProviderEvent]:
        yield ChatProviderEvent(type="delta", delta="已经生成的部分回答")
        raise RuntimeError("模拟上游断流")


def parse_sse_frames(payload: str) -> list[tuple[str, dict[str, object]]]:
    """把 SSE 原始文本解析成事件与 JSON 载荷。"""
    frames: list[tuple[str, dict[str, object]]] = []
    for block in payload.strip().split("\n\n"):
        if not block:
            continue
        event_name = ""
        data = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ")
            if line.startswith("data: "):
                data = line.removeprefix("data: ")
        frames.append((event_name, json.loads(data)))
    return frames


async def create_model_config(
    db_session: AsyncSession,
    test_settings: Settings,
    *,
    name: str,
    model_id: str,
    is_enabled: bool = True,
    is_default: bool = False,
) -> ModelConfigRead:
    """为 Chat API 测试创建模型配置。"""
    return await ModelConfigService(
        db_session,
        cipher=ModelCredentialCipher(test_settings),
    ).create(
        ModelConfigCreate(
            name=name,
            base_url="https://api.deepseek.com",
            model_id=model_id,
            api_key=f"sk-{model_id}-12345678",
            is_enabled=is_enabled,
            is_default=is_default,
        )
    )


async def test_create_session_binds_default_model(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """未显式选模型时，会话应固定绑定唯一默认模型。"""
    model = await create_model_config(
        db_session,
        test_settings,
        name="快速问答",
        model_id="deepseek-v4-flash",
        is_default=True,
    )

    response = await chat_client.post("/api/v1/chat/sessions", json={"title": "默认模型会话"})

    assert response.status_code == 200
    assert response.json()["model_config_id"] == str(model.id)
    assert response.json()["model_name"] == "快速问答"


async def test_create_session_accepts_explicit_enabled_model(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """显式选择启用模型时，会话应绑定该模型而不是默认模型。"""
    await create_model_config(
        db_session,
        test_settings,
        name="默认模型",
        model_id="default-model",
        is_default=True,
    )
    selected = await create_model_config(
        db_session,
        test_settings,
        name="深度模型",
        model_id="deep-model",
    )

    response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "显式模型会话", "model_config_id": str(selected.id)},
    )

    assert response.status_code == 200
    assert response.json()["model_config_id"] == str(selected.id)
    assert response.json()["model_name"] == "深度模型"


async def test_create_session_rejects_disabled_model(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """停用模型不能创建新会话。"""
    disabled = await create_model_config(
        db_session,
        test_settings,
        name="停用模型",
        model_id="disabled-model",
        is_enabled=False,
    )

    response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "错误模型会话", "model_config_id": str(disabled.id)},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "MODEL_CONFIG_DISABLED"


async def test_stream_route_supports_provider_injection_and_persists_citations(
    chat_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """聊天流应输出 meta/delta/citation/done，并把引用持久化到历史。"""
    document_service = DocumentService(db_session)
    await document_service.ingest_bytes(
        filename="report.html",
        content_type="text/html",
        payload=b"<html><body><h1>\xe6\x96\xb0\xe8\x83\xbd\xe6\xba\x90\xe7\xa0\x94\xe6\x8a\xa5</h1><p>\xe6\x99\xaf\xe6\xb0\x94\xe5\xba\xa6\xe4\xbf\xae\xe5\xa4\x8d\xe5\xb8\xa6\xe5\x8a\xa8\xe4\xbc\xb0\xe5\x80\xbc\xe5\x9b\x9e\xe5\xbd\x92</p></body></html>",
        owner_user_id="owner-1",
        classification=1,
        allowed_group_ids=["research"],
        allow_external_llm=True,
    )

    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_chat_provider] = lambda: FakeChatProvider()

    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "新能源讨论"},
    )
    session_id = session_response.json()["id"]

    async with chat_client.stream(
        "POST",
        f"/api/v1/chat/sessions/{session_id}/messages/stream",
        json={"content": "请总结新能源景气度"},
    ) as response:
        assert response.status_code == 200
        body = ""
        async for chunk in response.aiter_text():
            body += chunk

    frames = parse_sse_frames(body)
    assert [name for name, _ in frames] == [
        "meta",
        "citation",
        "delta",
        "citation",
        "delta",
        "done",
    ]
    assert frames[0][1]["session_id"] == session_id
    assert "document_title" in frames[1][1]
    assert frames[-1][1]["content"] == "基于研报内容，景气度正在修复。"

    history_response = await chat_client.get(
        f"/api/v1/chat/sessions/{session_id}",
    )
    history = history_response.json()

    assert [message["role"] for message in history["messages"]] == ["user", "assistant"]
    assert history["messages"][1]["citations"][0]["document_title"] == "report.html"
    external_audit = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "CHAT_EXTERNAL_CONTEXT_SENT")
    )
    assert external_audit is not None
    assert external_audit.metadata_json["document_ids"]


async def test_stream_route_returns_503_when_openai_key_missing(
    chat_client: AsyncClient,
) -> None:
    """未配置 OpenAI API Key 时应明确返回 503，而不是在流内静默失败。"""
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "缺少模型配置"},
    )
    session_id = session_response.json()["id"]

    response = await chat_client.post(
        f"/api/v1/chat/sessions/{session_id}/messages/stream",
        json={"content": "测试"},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "OPENAI_NOT_CONFIGURED"


async def test_stream_uses_model_bound_to_session_from_database(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """无旧环境变量时，聊天应解密会话绑定的数据库模型并完成流式返回。"""
    await create_model_config(
        db_session,
        test_settings,
        name="DeepSeek 快速问答",
        model_id="deepseek-v4-flash",
        is_default=True,
    )

    async def fake_stream(
        provider: OpenAICompatibleChatProvider,
        request: ChatProviderRequest,
    ) -> AsyncIterator[ChatProviderEvent]:
        assert provider.model_id == "deepseek-v4-flash"
        assert request.session_id
        yield ChatProviderEvent(type="delta", delta="数据库模型链路已跑通")

    monkeypatch.setattr(OpenAICompatibleChatProvider, "stream_response", fake_stream)
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "数据库模型测试"},
    )

    response = await chat_client.post(
        f"/api/v1/chat/sessions/{session_response.json()['id']}/messages/stream",
        json={"content": "测试数据库配置"},
    )

    assert response.status_code == 200
    frames = parse_sse_frames(response.text)
    assert frames[-1][0] == "done"
    assert frames[-1][1]["content"] == "数据库模型链路已跑通"


async def test_disabled_model_stops_existing_session_from_streaming(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """管理员停用模型后，已绑定的旧会话也必须立即失效。"""
    bound_model = await create_model_config(
        db_session,
        test_settings,
        name="待停用模型",
        model_id="model-to-disable",
        is_default=True,
    )
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "绑定后停用"},
    )
    await create_model_config(
        db_session,
        test_settings,
        name="替代模型",
        model_id="replacement-model",
        is_default=True,
    )
    await ModelConfigService(
        db_session,
        cipher=ModelCredentialCipher(test_settings),
    ).update(bound_model.id, ModelConfigUpdate(is_enabled=False))

    response = await chat_client.post(
        f"/api/v1/chat/sessions/{session_response.json()['id']}/messages/stream",
        json={"content": "不应再调用已停用模型"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "MODEL_CONFIG_DISABLED"


async def test_legacy_session_without_model_lazily_binds_database_default(
    chat_client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    authenticated_principal: AuthenticatedPrincipal,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """迁移前 model_config_id 为空的会话应在首次聊天时固定默认模型。"""
    default_model = await create_model_config(
        db_session,
        test_settings,
        name="迁移默认模型",
        model_id="migration-default",
        is_default=True,
    )
    legacy_session = ChatSession(
        user_id=str(authenticated_principal.user_id),
        title="迁移前会话",
        model_config_id=None,
    )
    db_session.add(legacy_session)
    await db_session.commit()
    await db_session.refresh(legacy_session)
    legacy_session_id = legacy_session.id

    async def fake_stream(
        provider: OpenAICompatibleChatProvider,
        request: ChatProviderRequest,
    ) -> AsyncIterator[ChatProviderEvent]:
        assert provider.model_id == "migration-default"
        yield ChatProviderEvent(type="delta", delta="旧会话已迁移")

    monkeypatch.setattr(OpenAICompatibleChatProvider, "stream_response", fake_stream)
    response = await chat_client.post(
        f"/api/v1/chat/sessions/{legacy_session_id}/messages/stream",
        json={"content": "继续旧会话"},
    )

    assert response.status_code == 200
    db_session.expire_all()
    migrated = await db_session.get(ChatSession, legacy_session_id)
    assert migrated is not None
    assert migrated.model_config_id == default_model.id


async def test_partial_stream_is_preserved_as_incomplete_history(
    chat_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """上游断流后已展示的回答必须保留，并明确标记为未完成。"""
    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_chat_provider] = lambda: PartialFailingProvider()
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "断流恢复"},
    )

    response = await chat_client.post(
        f"/api/v1/chat/sessions/{session_response.json()['id']}/messages/stream",
        json={"content": "模拟断流"},
    )

    assert response.status_code == 200
    frames = parse_sse_frames(response.text)
    assert [name for name, _ in frames][-2:] == ["delta", "error"]
    assistant = await db_session.scalar(
        select(ChatMessage).where(
            ChatMessage.session_id == UUID(session_response.json()["id"]),
            ChatMessage.role == "assistant",
        )
    )
    assert assistant is not None
    assert assistant.content == "已经生成的部分回答"
    assert assistant.message_metadata["status"] == "incomplete"

    history = await chat_client.get(f"/api/v1/chat/sessions/{session_response.json()['id']}")
    assert history.json()["messages"][-1]["status"] == "incomplete"


async def test_chat_routes_require_chat_permission(chat_client: AsyncClient) -> None:
    """聊天接口应复用真实权限体系，而不是信任请求头。"""
    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_current_principal] = lambda: AuthenticatedPrincipal(
        user_id=uuid4(),
        username="viewer",
        is_active=True,
        clearance_level=10,
        permissions={"document:read"},
        roles=["research"],
    )

    response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "无聊天权限"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTH_INSUFFICIENT_PERMISSIONS"


async def test_chat_stream_has_independent_model_rate_limit(chat_client: AsyncClient) -> None:
    """模型流式调用应按登录用户单独限流，避免单人耗尽配额。"""
    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.state.rate_limiters.chat = InMemoryRateLimiter(limit=1, window_seconds=60)
    app.dependency_overrides[get_chat_provider] = lambda: FakeChatProvider()
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "限流测试"},
    )
    session_id = session_response.json()["id"]

    first = await chat_client.post(
        f"/api/v1/chat/sessions/{session_id}/messages/stream",
        json={"content": "第一次请求"},
    )
    second = await chat_client.post(
        f"/api/v1/chat/sessions/{session_id}/messages/stream",
        json={"content": "第二次请求"},
    )

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "RATE_LIMITED"


async def test_chat_does_not_send_unapproved_document_to_external_model(
    chat_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """未明确允许外部模型的文档即使用户可见，也不得进入模型上下文。"""
    await DocumentService(db_session).ingest_bytes(
        filename="private-note.html",
        content_type="text/html",
        payload="<html><body><p>独家调研结论不得出境</p></body></html>".encode(),
        owner_user_id=None,
        classification=1,
        allowed_group_ids=["research"],
        allow_external_llm=False,
    )
    provider = CapturingChatProvider()
    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_chat_provider] = lambda: provider
    session_response = await chat_client.post(
        "/api/v1/chat/sessions",
        json={"title": "出境闸门"},
    )

    response = await chat_client.post(
        f"/api/v1/chat/sessions/{session_response.json()['id']}/messages/stream",
        json={"content": "请总结独家调研结论"},
    )

    assert response.status_code == 200
    assert provider.last_request is not None
    assert provider.last_request.citations == []
