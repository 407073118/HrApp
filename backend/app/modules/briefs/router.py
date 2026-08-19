"""盘前早报路由。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.briefs.schemas import (
    BriefArchiveRequest,
    BriefCreate,
    BriefCreateRequest,
    BriefListResponse,
    BriefPublishRequest,
    BriefRead,
    BriefReturnToDraftRequest,
    BriefReviewRequest,
    BriefUpdate,
)
from app.modules.briefs.services import BriefService
from app.modules.reports.access import resolve_viewer_level

router = APIRouter(prefix="/briefs", tags=["盘前早报"])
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
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]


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
