"""文档资料库 API 测试。"""

from __future__ import annotations

from typing import Any, cast
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.access import ClearanceLevel
from app.modules.chat.dependencies import get_chat_settings
from app.modules.documents.service import DocumentService


async def test_upload_list_detail_and_delete_document(
    chat_client: AsyncClient,
) -> None:
    """文档资料库应支持上传、列表、详情和删除。"""
    upload_response = await chat_client.post(
        "/api/v1/documents",
        data={"classification": "internal", "allowed_group_ids": "research"},
        files={
            "file": (
                "strategy.html",
                "<html><body><p>行业景气修复</p></body></html>",
                "text/html",
            )
        },
    )

    assert upload_response.status_code == 201
    document_id = upload_response.json()["id"]
    assert upload_response.json()["storage_mode"] == "extracted_text_only"
    assert upload_response.json()["allow_external_llm"] is False

    list_response = await chat_client.get("/api/v1/documents?page=1&page_size=20")
    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["id"] == document_id

    detail_response = await chat_client.get(f"/api/v1/documents/{document_id}")
    assert detail_response.status_code == 200
    assert detail_response.json()["filename"] == "strategy.html"

    delete_response = await chat_client.delete(f"/api/v1/documents/{document_id}")
    assert delete_response.status_code == 204

    deleted_detail = await chat_client.get(f"/api/v1/documents/{document_id}")
    assert deleted_detail.status_code == 404


async def test_document_routes_enforce_permissions_and_access_filtering(
    chat_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """读取需 document:read，写入需 document:write，且返回必须按主体过滤。"""
    service = DocumentService(db_session)
    own_doc = await service.ingest_bytes(
        filename="own.html",
        content_type="text/html",
        payload="<html><body><p>研究组可见</p></body></html>".encode(),
        owner_user_id=None,
        classification=ClearanceLevel.INTERNAL,
        allowed_group_ids=["research"],
    )
    await service.ingest_bytes(
        filename="secret.html",
        content_type="text/html",
        payload="<html><body><p>策略组机密</p></body></html>".encode(),
        owner_user_id=None,
        classification=ClearanceLevel.SECRET,
        allowed_group_ids=["strategy"],
    )

    list_response = await chat_client.get("/api/v1/documents?page=1&page_size=20")
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()["items"]] == [str(own_doc.id)]

    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_current_principal] = lambda: AuthenticatedPrincipal(
        user_id=uuid4(),
        username="reader-without-write",
        is_active=True,
        clearance_level=10,
        permissions={"document:read"},
        roles=["research"],
    )
    forbidden_upload = await chat_client.post(
        "/api/v1/documents",
        data={"classification": "internal"},
        files={"file": ("strategy.html", "<html><body><p>test</p></body></html>", "text/html")},
    )
    assert forbidden_upload.status_code == 403


async def test_upload_rejects_oversized_or_unsupported_files(
    chat_client: AsyncClient,
    test_settings: Settings,
) -> None:
    """上传应校验大小、MIME 与扩展名。"""
    app = cast(Any, cast(ASGITransport, chat_client._transport).app)
    app.dependency_overrides[get_chat_settings] = lambda: test_settings.model_copy(
        update={"max_upload_bytes": 16}
    )

    oversized = await chat_client.post(
        "/api/v1/documents",
        data={"classification": "internal"},
        files={"file": ("large.html", "x" * 32, "text/html")},
    )
    assert oversized.status_code == 413

    unsupported = await chat_client.post(
        "/api/v1/documents",
        data={"classification": "internal"},
        files={"file": ("script.exe", "abc", "application/octet-stream")},
    )
    assert unsupported.status_code == 415


async def test_document_writer_cannot_delete_another_owners_document(
    chat_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """普通写入者即使能看到同组文档，也不得删除他人资料。"""
    document = await DocumentService(db_session).ingest_bytes(
        filename="other-owner.html",
        content_type="text/html",
        payload="<html><body><p>他人研报</p></body></html>".encode(),
        owner_user_id=str(uuid4()),
        classification=ClearanceLevel.INTERNAL,
        allowed_group_ids=["research"],
    )

    response = await chat_client.delete(f"/api/v1/documents/{document.id}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "DOCUMENT_DELETE_FORBIDDEN"
