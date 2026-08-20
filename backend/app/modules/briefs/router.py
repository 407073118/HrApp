"""盘前早报路由。"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.briefs.importer import parse_brief_html
from app.modules.briefs.schemas import (
    AdminBriefListResponse,
    AdminBriefRead,
    BriefArchiveRequest,
    BriefCreate,
    BriefCreateRequest,
    BriefListResponse,
    BriefPublishRequest,
    BriefRead,
    BriefReturnToDraftRequest,
    BriefReviewRequest,
    BriefStatus,
    BriefUpdate,
    ClassificationName,
)
from app.modules.briefs.services import AdminBriefListQuery, BriefService
from app.modules.reports.access import resolve_viewer_level

router = APIRouter(prefix="/briefs", tags=["盘前早报"])
admin_router = APIRouter(prefix="/admin/briefs", tags=["日报管理后台"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
BriefReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:read")),
]
BriefWriterDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:write")),
]
BriefReviewerDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:review")),
]
BriefPublisherDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:publish")),
]
BriefImporterDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:write", "brief:publish")),
]
AdminBriefReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("brief:read", "brief:publish")),
]
SettingsDep = Annotated[Settings, Depends(get_settings)]
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]


@admin_router.get("", response_model=AdminBriefListResponse, summary="后台分页查询日报")
async def list_admin_briefs(
    session: SessionDep,
    principal: AdminBriefReaderDep,
    page: PageQuery = 1,
    page_size: PageSizeQuery = 20,
    status: Annotated[BriefStatus | None, Query()] = None,
    query: Annotated[str | None, Query(min_length=1)] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> AdminBriefListResponse:
    """返回后台列表视图所需的全部状态日报。"""
    service = BriefService(session)
    return await service.list_admin_briefs(
        viewer_level=resolve_viewer_level(principal),
        query=AdminBriefListQuery(
            page=page,
            page_size=page_size,
            status=status,
            query=query,
            date_from=date_from,
            date_to=date_to,
        ),
    )


@admin_router.post(
    "/import",
    response_model=AdminBriefRead,
    status_code=201,
    summary="上传 HTML 日报并直接发布",
)
async def import_and_publish_brief(
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    principal: BriefImporterDep,
    file: Annotated[UploadFile, File(...)],
    brief_date: Annotated[date | None, Form()] = None,
    title: Annotated[str | None, Form(max_length=200)] = None,
    classification: Annotated[ClassificationName, Form()] = "internal",
) -> AdminBriefRead:
    """接收本地 HTML，自动结构化并直接发布，不经过审核状态。"""
    filename = Path(file.filename or "").name
    if Path(filename).suffix.casefold() not in {".html", ".htm"}:
        raise AppError(
            code="BRIEF_IMPORT_FILE_TYPE_INVALID",
            message="只支持上传 HTML 日报",
            status_code=415,
        )
    content = await _read_upload_limited(file=file, max_bytes=settings.max_upload_bytes)
    parsed = parse_brief_html(
        content,
        filename=filename,
        title_override=title,
        date_override=brief_date,
    )
    command = BriefCreate(
        title=parsed.title,
        brief_date=parsed.brief_date,
        summary=parsed.summary,
        payload=parsed.payload,
        classification=classification,
        author_id=str(principal.user_id),
    )
    result, created = await BriefService(
        session,
        storage_root=settings.storage_path,
    ).import_and_publish(
        command,
        publisher_id=str(principal.user_id),
        source_filename=filename,
        source_bytes=content,
    )
    if not created:
        response.status_code = 200
    return result


@admin_router.get(
    "/{brief_id}/source",
    summary="下载后台导入的原始 HTML 日报",
)
async def download_admin_brief_source(
    brief_id: UUID,
    session: SessionDep,
    settings: SettingsDep,
    principal: AdminBriefReaderDep,
) -> FileResponse:
    """下载管理员可追溯的原始日报文件。"""
    record, file_path = await BriefService(
        session,
        storage_root=settings.storage_path,
    ).get_source_download(
        brief_id,
        viewer_level=resolve_viewer_level(principal),
    )
    return FileResponse(
        path=file_path,
        media_type="text/html; charset=utf-8",
        filename=record.source_filename or file_path.name,
    )


@admin_router.get("/{brief_id}", response_model=AdminBriefRead, summary="后台读取日报详情")
async def get_admin_brief(
    brief_id: UUID,
    session: SessionDep,
    principal: AdminBriefReaderDep,
) -> AdminBriefRead:
    """后台详情允许读取全部状态，但仍遵守密级过滤。"""
    return await BriefService(session).get_admin_brief(
        brief_id,
        viewer_level=resolve_viewer_level(principal),
    )


async def _read_upload_limited(*, file: UploadFile, max_bytes: int) -> bytes:
    """流式读取上传内容，并在超过配置上限时立即停止。"""
    chunks: list[bytes] = []
    total = 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise AppError(
                code="BRIEF_IMPORT_FILE_TOO_LARGE",
                message="日报文件超过上传大小限制",
                status_code=413,
                details={"max_upload_bytes": max_bytes},
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("", response_model=BriefListResponse, summary="分页查询早报")
async def list_briefs(
    session: SessionDep,
    current_user: BriefReaderDep,
    page: PageQuery = 1,
    page_size: PageSizeQuery = 20,
) -> BriefListResponse:
    """分页读取普通可见的早报。"""
    service = BriefService(session)
    return await service.list_briefs(
        viewer_level=resolve_viewer_level(current_user),
        page=page,
        page_size=page_size,
    )


@router.get("/{brief_id}", response_model=BriefRead, summary="读取早报详情")
async def get_brief(
    brief_id: UUID,
    session: SessionDep,
    current_user: BriefReaderDep,
) -> BriefRead:
    """读取单篇早报详情。"""
    service = BriefService(session)
    return await service.get_brief(brief_id, viewer_level=resolve_viewer_level(current_user))


@router.post("", response_model=BriefRead, status_code=201, summary="创建早报草稿")
async def create_brief(
    payload: BriefCreateRequest,
    session: SessionDep,
    principal: BriefWriterDep,
) -> BriefRead:
    """创建新的早报草稿。"""
    service = BriefService(session)
    command: BriefCreate = payload.to_command(author_id=str(principal.user_id))
    return await service.create_brief(command)


@router.patch("/{brief_id}", response_model=BriefRead, summary="更新早报内容")
async def update_brief(
    brief_id: UUID,
    payload: BriefUpdate,
    session: SessionDep,
    principal: BriefWriterDep,
) -> BriefRead:
    """更新草稿或审核中的早报。"""
    service = BriefService(session)
    return await service.update_brief(
        brief_id,
        payload,
        actor_id=str(principal.user_id),
        allow_edit_any="brief:edit:any" in principal.permissions,
    )


@router.post("/{brief_id}/submit-review", response_model=BriefRead, summary="送审早报")
async def submit_brief_for_review(
    brief_id: UUID,
    payload: BriefReviewRequest,
    session: SessionDep,
    principal: BriefWriterDep,
) -> BriefRead:
    """将草稿提交至审核状态。"""
    service = BriefService(session)
    return await service.submit_for_review(
        brief_id,
        reviewer_id=str(payload.reviewer_id),
        review_notes=payload.review_notes,
        actor_id=str(principal.user_id),
        allow_edit_any="brief:edit:any" in principal.permissions,
    )


@router.post("/{brief_id}/return-draft", response_model=BriefRead, summary="退回草稿")
async def return_brief_to_draft(
    brief_id: UUID,
    payload: BriefReturnToDraftRequest,
    session: SessionDep,
    principal: BriefReviewerDep,
) -> BriefRead:
    """审核不通过时退回草稿。"""
    service = BriefService(session)
    return await service.return_to_draft(
        brief_id,
        payload,
        actor_id=str(principal.user_id),
        allow_review_any="brief:review:any" in principal.permissions,
    )


@router.post("/{brief_id}/publish", response_model=BriefRead, summary="发布早报")
async def publish_brief(
    brief_id: UUID,
    payload: BriefPublishRequest,
    session: SessionDep,
    principal: BriefPublisherDep,
) -> BriefRead:
    """发布审核通过的早报。"""
    service = BriefService(session)
    return await service.publish_brief(brief_id, publisher_id=str(principal.user_id))


@router.post("/{brief_id}/archive", response_model=BriefRead, summary="归档早报")
async def archive_brief(
    brief_id: UUID,
    payload: BriefArchiveRequest,
    session: SessionDep,
    principal: BriefPublisherDep,
) -> BriefRead:
    """归档已发布的早报。"""
    service = BriefService(session)
    return await service.archive_brief(
        brief_id,
        archived_by=str(principal.user_id),
        reason=payload.reason,
    )
