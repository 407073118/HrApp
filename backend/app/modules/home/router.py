"""移动首页聚合路由。"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.home.schemas import HomeFeedRead
from app.modules.home.services import HomeService
from app.modules.reports.access import resolve_viewer_level

router = APIRouter(prefix="/home", tags=["移动首页"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
HomeReaderDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("home:read")),
]
TradeDateQuery = Annotated[date | None, Query(alias="trade_date")]


@router.get("", response_model=HomeFeedRead, summary="读取移动首页聚合内容")
async def get_home_feed(
    session: SessionDep,
    current_user: HomeReaderDep,
    trade_date: TradeDateQuery = None,
) -> HomeFeedRead:
    """返回移动首页一次请求即可渲染的完整内容。"""
    effective_trade_date = trade_date or date.today()
    service = HomeService(session)
    return await service.get_home_feed(
        trade_date=effective_trade_date,
        viewer_level=resolve_viewer_level(current_user),
        user_id=current_user.user_id,
    )
