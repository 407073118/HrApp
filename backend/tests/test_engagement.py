"""内容已读回执测试。"""

from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.base import Base
from app.db.session import DatabaseManager
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.engagement.models import ContentReadReceipt
from app.modules.engagement.service import mark_resource_read
from app.modules.reports.schemas import ReportCreate
from app.modules.reports.services import ReportService


@pytest.fixture
async def engagement_session(test_settings: Settings) -> AsyncIterator[AsyncSession]:
    """创建已读模块隔离数据库。"""
    database = DatabaseManager(test_settings)
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session_factory() as session:
        yield session
    await database.dispose()


async def test_mark_report_read_is_idempotent(engagement_session: AsyncSession) -> None:
    """同一用户重复打开研报应更新同一条回执，不产生重复记录。"""
    report_service = ReportService(engagement_session)
    report = await report_service.create_report(
        ReportCreate(
            title="已读测试研报",
            summary="测试摘要",
            body="测试正文",
            classification="internal",
            author_id=str(uuid4()),
        )
    )
    await report_service.publish_report(report.id, publisher_id=str(uuid4()))
    principal = AuthenticatedPrincipal(
        user_id=uuid4(),
        username="reader",
        is_active=True,
        clearance_level=10,
        permissions={"report:read", "home:read"},
        roles=["viewer"],
    )

    first = await mark_resource_read(
        engagement_session,
        principal=principal,
        resource_type="report",
        resource_id=report.id,
    )
    second = await mark_resource_read(
        engagement_session,
        principal=principal,
        resource_type="report",
        resource_id=report.id,
    )
    count = await engagement_session.scalar(select(func.count()).select_from(ContentReadReceipt))

    assert first.id == second.id
    assert second.read_at >= first.read_at
    assert count == 1
