"""文档检索路由。"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.access import ClearanceLevel, build_access_context
from app.modules.documents.dependencies import (
    get_document_settings,
    get_optional_embedding_provider,
)
from app.modules.documents.embeddings import EmbeddingProvider
from app.modules.documents.schemas import (
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentSearchRequest,
    DocumentSearchResult,
    DocumentSummaryResponse,
)
from app.modules.documents.service import (
    DocumentListQuery,
    DocumentService,
    RetrievalQuery,
    serialize_document_metadata,
    serialize_retrieved_chunk,
)

documents_router = APIRouter(prefix="/documents", tags=["文档检索"])
DocumentReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("document:read")),
]
DocumentWriterDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("document:write")),
]
DocumentSettingsDep = Annotated[Settings, Depends(get_document_settings)]
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "text/html",
    "application/xhtml+xml",
}
ALLOWED_EXTENSIONS = {".pdf", ".html", ".htm"}


@documents_router.post(
    "",
    response_model=DocumentSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="上传并入库文档",
)
async def upload_document(
    principal: DocumentWriterDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: DocumentSettingsDep,
    file: Annotated[UploadFile, File(...)],
    classification: Annotated[str, Form(...)],
    allow_external_llm: Annotated[bool, Form()] = False,
    allowed_user_ids: Annotated[str | None, Form()] = None,
    allowed_group_ids: Annotated[str | None, Form()] = None,
    embedding_provider: Annotated[
        EmbeddingProvider | None,
        Depends(get_optional_embedding_provider),
    ] = None,
) -> DocumentSummaryResponse:
    """上传 HTML/PDF 文档，并仅持久化抽取文本与权限元数据。"""
    payload = await _read_upload_limited(file=file, max_bytes=settings.max_upload_bytes)
    _validate_upload(file=file, payload=payload, settings=settings)
    if allow_external_llm and "document:externalize" not in principal.permissions:
        raise AppError(
            code="DOCUMENT_EXTERNAL_LLM_FORBIDDEN",
            message="当前用户无权允许文档进入外部模型",
            status_code=403,
        )
    service = DocumentService(session, embedding_provider=embedding_provider)
    document = await service.ingest_bytes(
        filename=file.filename or "upload.bin",
        content_type=file.content_type or "application/octet-stream",
        payload=payload,
        owner_user_id=str(principal.user_id),
        classification=ClearanceLevel.from_value(classification),
        allowed_user_ids=_parse_form_list(allowed_user_ids),
        allowed_group_ids=_parse_form_list(allowed_group_ids),
        allow_external_llm=allow_external_llm,
    )
    return DocumentSummaryResponse.model_validate(serialize_document_metadata(document))


@documents_router.get("", response_model=DocumentListResponse, summary="分页列出文档")
async def list_documents(
    principal: DocumentReaderDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: PageQuery = 1,
    page_size: PageSizeQuery = 20,
) -> DocumentListResponse:
    """分页返回主体可见的文档元数据。"""
    service = DocumentService(session)
    access = build_access_context(principal)
    items, total = await service.list_documents(
        DocumentListQuery(page=page, page_size=page_size),
        access=access,
    )
    return DocumentListResponse(
        page=page,
        page_size=page_size,
        total=total,
        items=[
            DocumentSummaryResponse.model_validate(serialize_document_metadata(document))
            for document in items
        ],
    )


@documents_router.get(
    "/{document_id}",
    response_model=DocumentDetailResponse,
    summary="读取文档详情",
)
async def get_document(
    document_id: UUID,
    principal: DocumentReaderDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DocumentDetailResponse:
    """返回单篇文档的元数据与抽取文本。"""
    service = DocumentService(session)
    document = await service.get_document(
        document_id=document_id,
        access=build_access_context(principal),
    )
    payload = serialize_document_metadata(document)
    payload["text_content"] = document.text_content
    payload["extraction_metadata"] = dict(document.extraction_metadata)
    return DocumentDetailResponse.model_validate(payload)


@documents_router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="删除文档",
)
async def delete_document(
    document_id: UUID,
    principal: DocumentWriterDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    """删除文档及其分块。"""
    service = DocumentService(session)
    await service.delete_document(
        document_id=document_id,
        access=build_access_context(principal),
        allow_delete_any="document:delete:any" in principal.permissions,
    )


@documents_router.post(
    "/search",
    response_model=list[DocumentSearchResult],
    summary="按权限检索文档分块",
)
async def search_documents(
    payload: DocumentSearchRequest,
    principal: DocumentReaderDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    embedding_provider: Annotated[
        EmbeddingProvider | None,
        Depends(get_optional_embedding_provider),
    ],
) -> list[DocumentSearchResult]:
    """按当前用户权限返回可引用的文档片段。"""
    service = DocumentService(session, embedding_provider=embedding_provider)
    results = await service.search_chunks(
        RetrievalQuery(query=payload.query, top_k=payload.top_k),
        access=build_access_context(principal),
    )
    return [DocumentSearchResult(**serialize_retrieved_chunk(item)) for item in results]


def _parse_form_list(raw_value: str | None) -> list[str]:
    """解析、去重并限制逗号分隔的文档授权列表。"""
    if raw_value is None:
        return []
    items = list(dict.fromkeys(item.strip() for item in raw_value.split(",") if item.strip()))
    if len(items) > 100 or any(len(item) > 128 for item in items):
        raise AppError(
            code="DOCUMENT_ACCESS_LIST_INVALID",
            message="文档授权列表最多100项，每项最长128字符",
            status_code=422,
        )
    return items


def _validate_upload(*, file: UploadFile, payload: bytes, settings: Settings) -> None:
    """上传前校验 MIME、扩展名、大小和空文件。"""
    filename = file.filename or ""
    suffix = Path(filename).suffix.lower()
    content_type = file.content_type or ""
    if (
        not filename
        or suffix not in ALLOWED_EXTENSIONS
        or content_type not in ALLOWED_CONTENT_TYPES
    ):
        raise AppError(
            code="UNSUPPORTED_DOCUMENT",
            message="仅支持上传 HTML 和 PDF 文档",
            status_code=415,
        )
    if not payload:
        raise AppError(code="EMPTY_DOCUMENT", message="上传文件为空", status_code=400)
    if len(payload) > settings.max_upload_bytes:
        raise AppError(
            code="DOCUMENT_TOO_LARGE",
            message="上传文件超过大小限制",
            status_code=413,
            details={"max_upload_bytes": settings.max_upload_bytes},
        )
    if suffix == ".pdf" and content_type != "application/pdf":
        raise AppError(
            code="DOCUMENT_TYPE_MISMATCH",
            message="PDF扩展名与MIME类型不一致",
            status_code=400,
        )
    if suffix in {".html", ".htm"} and content_type not in {
        "text/html",
        "application/xhtml+xml",
    }:
        raise AppError(
            code="DOCUMENT_TYPE_MISMATCH",
            message="HTML扩展名与MIME类型不一致",
            status_code=400,
        )
    if suffix == ".pdf" and not payload.startswith(b"%PDF-"):
        raise AppError(
            code="INVALID_DOCUMENT_CONTENT",
            message="文件内容不是有效PDF",
            status_code=400,
        )
    if suffix in {".html", ".htm"}:
        prefix = payload[:8_192].lower()
        if not any(
            marker in prefix for marker in (b"<html", b"<!doctype", b"<body", b"<p", b"<h1")
        ):
            raise AppError(
                code="INVALID_DOCUMENT_CONTENT",
                message="文件内容不是有效HTML",
                status_code=400,
            )


async def _read_upload_limited(*, file: UploadFile, max_bytes: int) -> bytes:
    """分块读取上传内容，超过配额立即终止，避免大文件撑爆内存。"""
    chunks: list[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(min(1024 * 1024, max_bytes + 1))
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise AppError(
                code="DOCUMENT_TOO_LARGE",
                message="上传文件超过大小限制",
                status_code=413,
                details={"max_upload_bytes": max_bytes},
            )
        chunks.append(chunk)
    return b"".join(chunks)
