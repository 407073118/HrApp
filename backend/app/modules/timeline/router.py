"""时间线路由。"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.timeline.schemas import TimelineEventRead
from app.modules.timeline.services import TimelineService

router = APIRouter(prefix="/timeline", tags=["今日时间线"])
DateQuery = Annotated[date, Query(alias="date")]
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
TimelineReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("timeline:read")),
]


@router.get("/events", response_model=list[TimelineEventRead], summary="按日期查询已发布时间线")
async def list_timeline_events(
    target_date: DateQuery,
    session: SessionDep,
    _principal: TimelineReaderDep,
) -> list[TimelineEventRead]:
    """按日期查询面向移动端可见的时间线事件。"""
    service = TimelineService(session)
    return await service.list_events_by_date(target_date)
