"""研报路由。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.reports.access import resolve_viewer_level
from app.modules.reports.schemas import (
    ReportCreate,
    ReportCreateRequest,
    ReportListResponse,
    ReportPublishRequest,
    ReportRead,
    ReportUpdate,
)
from app.modules.reports.services import ReportService

router = APIRouter(prefix="/reports", tags=["研报"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
ReportReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("report:read")),
]
ReportWriterDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("report:write")),
]
ReportPublisherDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("report:publish")),
]
KeywordQuery = Annotated[str | None, Query(min_length=1)]
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]


@router.get("", response_model=ReportListResponse, summary="分页查询研报")
async def list_reports(
    session: SessionDep,
    current_user: ReportReaderDep,
    keyword: KeywordQuery = None,
    page: PageQuery = 1,
    page_size: PageSizeQuery = 20,
) -> ReportListResponse:
    """按关键词和密级分页查询已发布研报。"""
    service = ReportService(session)
    return await service.list_reports(
        keyword=keyword,
        viewer_level=resolve_viewer_level(current_user),
        page=page,
        page_size=page_size,
    )


@router.get("/{report_id}", response_model=ReportRead, summary="读取研报详情")
async def get_report(
    report_id: UUID,
    session: SessionDep,
    current_user: ReportReaderDep,
) -> ReportRead:
    """读取单篇已发布研报。"""
    service = ReportService(session)
    return await service.get_report(report_id, viewer_level=resolve_viewer_level(current_user))


@router.post("", response_model=ReportRead, status_code=201, summary="创建研报草稿")
async def create_report(
    payload: ReportCreateRequest,
    session: SessionDep,
    principal: ReportWriterDep,
) -> ReportRead:
    """创建研报草稿。"""
    service = ReportService(session)
    command: ReportCreate = payload.to_command(author_id=str(principal.user_id))
    return await service.create_report(command)


@router.patch("/{report_id}", response_model=ReportRead, summary="更新研报草稿")
async def update_report(
    report_id: UUID,
    payload: ReportUpdate,
    session: SessionDep,
    principal: ReportWriterDep,
) -> ReportRead:
    """更新草稿研报。"""
    service = ReportService(session)
    return await service.update_report(
        report_id,
        payload,
        actor_id=str(principal.user_id),
        allow_edit_any="report:edit:any" in principal.permissions,
    )


@router.post("/{report_id}/publish", response_model=ReportRead, summary="发布研报")
async def publish_report(
    report_id: UUID,
    payload: ReportPublishRequest,
    session: SessionDep,
    principal: ReportPublisherDep,
) -> ReportRead:
    """发布研报。"""
    service = ReportService(session)
    return await service.publish_report(report_id, publisher_id=str(principal.user_id))
