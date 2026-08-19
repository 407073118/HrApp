"""聊天流式接口测试。"""

import json
from collections.abc import AsyncIterator
from typing import Any, cast
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import InMemoryRateLimiter
from app.modules.audit.model import AuditLog
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.providers import (
    ChatProvider,
    ChatProviderCitation,
    ChatProviderEvent,
    ChatProviderRequest,
    get_chat_provider,
)
from app.modules.documents.service import DocumentService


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
