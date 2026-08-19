"""审计日志查询路由。"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.audit.schemas import AuditLogListResponse
from app.modules.audit.service import list_audit_logs
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal

router = APIRouter(prefix="/audit-logs", tags=["审计日志"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
AuditReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("audit:read")),
]
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]


@router.get("", response_model=AuditLogListResponse, summary="分页查询审计日志")
async def read_audit_logs(
    session: SessionDep,
    _principal: AuditReaderDep,
    user_id: UUID | None = None,
    action: str | None = None,
    status: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    page: PageQuery = 1,
    page_size: PageSizeQuery = 50,
) -> AuditLogListResponse:
    """按用户、操作、状态和时间窗口查询审计记录。"""
    return await list_audit_logs(
        session,
        user_id=user_id,
        action=action,
        status=status,
        created_from=created_from,
        created_to=created_to,
        page=page,
        page_size=page_size,
    )
