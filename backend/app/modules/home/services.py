"""移动首页聚合服务。"""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.briefs.models import Brief
from app.modules.engagement.models import ContentReadReceipt
from app.modules.home.schemas import (
    HomeBriefSummary,
    HomeFeedRead,
    HomeModuleBadge,
    HomeModuleBadges,
    HomeReportCard,
    HomeReportSection,
    HomeTimelineItem,
    HomeTimelineSection,
)
from app.modules.reports.access import PUBLIC_BRIEF_STATUSES, PUBLIC_REPORT_STATUSES
from app.modules.reports.models import Report
from app.modules.reports.schemas import ReportListResponse
from app.modules.reports.services import ReportService
from app.modules.timeline.services import TimelineService

HOME_TIMELINE_MAX_ITEMS = 12
HOME_REPORT_MAX_ITEMS = 5
UNREAD_COUNT_SEMANTICS = "tracked"


class HomeService:
    """聚合首页所需的跨模块读取逻辑。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.timeline_service = TimelineService(session)
        self.report_service = ReportService(session)

    async def get_home_feed(
        self,
        *,
        trade_date: date,
        viewer_level: int,
        user_id: UUID,
        now: datetime | None = None,
    ) -> HomeFeedRead:
        """按交易日构造首页完整响应。

        设计目标是让移动端通过一次请求完成首页渲染，因此这里统一聚合：
        1. 今日最新可见早报摘要
        2. 今日已发布时间线
        3. 最新可见研报
        4. 各模块总数与未读占位语义
        """
        effective_now = self._normalize_now(now)
        summary_brief = await self._get_latest_summary_brief(
            trade_date=trade_date,
            viewer_level=viewer_level,
        )
        brief_total_count = await self._count_visible_briefs(
            trade_date=trade_date,
            viewer_level=viewer_level,
        )
        brief_unread_count = await self._count_unread_briefs(
            trade_date=trade_date,
            viewer_level=viewer_level,
            user_id=user_id,
        )

        timeline_items = await self.timeline_service.list_events_by_date(
            trade_date,
            now=effective_now,
        )
        visible_timeline = [
            HomeTimelineItem.model_validate(item.model_dump()) for item in timeline_items
        ]
        timeline_section = HomeTimelineSection(
            items=visible_timeline[:HOME_TIMELINE_MAX_ITEMS],
            total_count=len(visible_timeline),
            max_items=HOME_TIMELINE_MAX_ITEMS,
        )
        timeline_unread_count = await self._count_unread_ids(
            user_id=user_id,
            resource_type="timeline",
            resource_ids=[item.id for item in visible_timeline],
        )

        reports_page = await self.report_service.list_reports(
            viewer_level=viewer_level,
            page=1,
            page_size=HOME_REPORT_MAX_ITEMS,
        )
        report_section = self._build_report_section(reports_page)
        report_unread_count = await self._count_unread_reports(
            viewer_level=viewer_level,
            user_id=user_id,
        )

        module_badges = HomeModuleBadges(
            briefs=self._build_badge(brief_total_count, brief_unread_count),
            timeline=self._build_badge(
                timeline_section.total_count,
                timeline_unread_count,
            ),
            reports=self._build_badge(report_section.total_count, report_unread_count),
        )
        return HomeFeedRead(
            trade_date=trade_date,
            summary_brief=summary_brief,
            timeline=timeline_section,
            reports=report_section,
            module_badges=module_badges,
        )

    async def _get_latest_summary_brief(
        self,
        *,
        trade_date: date,
        viewer_level: int,
    ) -> HomeBriefSummary | None:
        """读取当前交易日最新可见早报。"""
        statement = (
            select(Brief)
            .where(
                Brief.brief_date == trade_date,
                Brief.classification_level <= viewer_level,
                Brief.status.in_(tuple(PUBLIC_BRIEF_STATUSES)),
            )
            .order_by(
                Brief.published_at.desc().nullslast(),
                Brief.updated_at.desc(),
                Brief.created_at.desc(),
            )
            .limit(1)
        )
        brief = await self.session.scalar(statement)
        if brief is None:
            return None

        highlights = [
            item.strip()
            for item in brief.payload.get("highlights", [])
            if isinstance(item, str) and item.strip()
        ]
        return HomeBriefSummary(
            id=brief.id,
            title=brief.title,
            brief_date=brief.brief_date,
            summary=brief.summary,
            highlights=highlights,
            classification=brief.classification,
            published_at=brief.published_at,
        )

    async def _count_visible_briefs(
        self,
        *,
        trade_date: date,
        viewer_level: int,
    ) -> int:
        """统计交易日内可见早报总数。"""
        statement = (
            select(func.count())
            .select_from(Brief)
            .where(
                Brief.brief_date == trade_date,
                Brief.classification_level <= viewer_level,
                Brief.status.in_(tuple(PUBLIC_BRIEF_STATUSES)),
            )
        )
        return int((await self.session.scalar(statement)) or 0)

    async def _count_unread_briefs(
        self,
        *,
        trade_date: date,
        viewer_level: int,
        user_id: UUID,
    ) -> int:
        """统计当前交易日尚未阅读的可见早报。"""
        read_exists = exists(
            select(ContentReadReceipt.id).where(
                ContentReadReceipt.user_id == user_id,
                ContentReadReceipt.resource_type == "brief",
                ContentReadReceipt.resource_id == Brief.id,
            )
        )
        statement = (
            select(func.count())
            .select_from(Brief)
            .where(
                Brief.brief_date == trade_date,
                Brief.classification_level <= viewer_level,
                Brief.status.in_(tuple(PUBLIC_BRIEF_STATUSES)),
                ~read_exists,
            )
        )
        return int((await self.session.scalar(statement)) or 0)

    async def _count_unread_reports(self, *, viewer_level: int, user_id: UUID) -> int:
        """统计当前用户可见但尚未阅读的已发布研报。"""
        read_exists = exists(
            select(ContentReadReceipt.id).where(
                ContentReadReceipt.user_id == user_id,
                ContentReadReceipt.resource_type == "report",
                ContentReadReceipt.resource_id == Report.id,
            )
        )
        statement = (
            select(func.count())
            .select_from(Report)
            .where(
                Report.classification_level <= viewer_level,
                Report.status.in_(tuple(PUBLIC_REPORT_STATUSES)),
                ~read_exists,
            )
        )
        return int((await self.session.scalar(statement)) or 0)

    async def _count_unread_ids(
        self,
        *,
        user_id: UUID,
        resource_type: str,
        resource_ids: list[UUID],
    ) -> int:
        """根据已读回执计算给定内容ID集合的未读数。"""
        if not resource_ids:
            return 0
        read_count = await self.session.scalar(
            select(func.count())
            .select_from(ContentReadReceipt)
            .where(
                ContentReadReceipt.user_id == user_id,
                ContentReadReceipt.resource_type == resource_type,
                ContentReadReceipt.resource_id.in_(resource_ids),
            )
        )
        return len(resource_ids) - int(read_count or 0)

    def _build_report_section(self, page: ReportListResponse) -> HomeReportSection:
        """把研报分页结果转换为首页卡片结构。"""
        return HomeReportSection(
            items=[
                HomeReportCard(
                    id=item.id,
                    title=item.title,
                    summary=item.summary,
                    tags=item.tags,
                    classification=item.classification,
                    published_at=item.published_at,
                )
                for item in page.items
            ],
            total_count=page.total,
            max_items=HOME_REPORT_MAX_ITEMS,
        )

    def _build_badge(self, total_count: int, unread_count: int) -> HomeModuleBadge:
        """构造包含真实未读统计的首页角标。"""
        return HomeModuleBadge(
            total_count=total_count,
            unread_count=unread_count,
            unread_count_semantics=UNREAD_COUNT_SEMANTICS,
        )

    @staticmethod
    def _normalize_now(now: datetime | None) -> datetime:
        """归一化当前时间，便于时间线计算运行态。"""
        if now is None:
            return datetime.now(UTC)
        if now.tzinfo is None:
            return now.replace(tzinfo=UTC)
        return now.astimezone(UTC)
