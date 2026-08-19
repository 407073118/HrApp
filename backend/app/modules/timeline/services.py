"""时间线服务。"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import utc_now
from app.modules.timeline.models import TimelineEvent
from app.modules.timeline.schemas import TimelineEventCreate, TimelineEventRead


class TimelineService:
    """封装时间线的创建和查询逻辑。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_event(self, payload: TimelineEventCreate) -> TimelineEventRead:
        """创建时间线事件。"""
        record = TimelineEvent(
            title=payload.title,
            description=payload.description,
            event_date=payload.event_date,
            starts_at=payload.starts_at,
            ends_at=payload.ends_at,
            source=payload.source,
            is_published=payload.is_published,
            published_at=utc_now() if payload.is_published else None,
            target_type=payload.target_type,
            target_id=payload.target_id,
            target_url=str(payload.target_url) if payload.target_url is not None else None,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record, now=payload.starts_at.astimezone(UTC))

    async def list_events_by_date(
        self, target_date: date, *, now: datetime | None = None
    ) -> list[TimelineEventRead]:
        """按日期返回已发布事件，并计算运行时状态。"""
        statement = (
            select(TimelineEvent)
            .where(
                TimelineEvent.event_date == target_date,
                TimelineEvent.is_published.is_(True),
            )
            .order_by(TimelineEvent.starts_at.asc(), TimelineEvent.created_at.asc())
        )
        rows = (await self.session.scalars(statement)).all()
        effective_now = now or utc_now()
        return [self._to_read_model(row, now=effective_now) for row in rows]

    def _to_read_model(self, record: TimelineEvent, *, now: datetime) -> TimelineEventRead:
        """把数据库模型转换为输出Schema。"""
        runtime_status = self._compute_runtime_status(record, now=now)
        return TimelineEventRead.model_validate(
            {
                "id": record.id,
                "title": record.title,
                "description": record.description,
                "event_date": record.event_date,
                "starts_at": record.starts_at,
                "ends_at": record.ends_at,
                "source": record.source,
                "is_published": record.is_published,
                "runtime_status": runtime_status,
                "target_type": record.target_type,
                "target_id": record.target_id,
                "target_url": record.target_url,
            }
        )

    @staticmethod
    def _compute_runtime_status(record: TimelineEvent, *, now: datetime) -> str:
        """根据当前时间推导事件状态。"""
        normalized_now = TimelineService._ensure_timezone(now)
        normalized_start = TimelineService._ensure_timezone(record.starts_at)
        normalized_end = TimelineService._ensure_timezone(record.ends_at)
        if normalized_now < normalized_start:
            return "upcoming"
        if normalized_start <= normalized_now <= normalized_end:
            return "ongoing"
        return "completed"

    @staticmethod
    def _ensure_timezone(value: datetime) -> datetime:
        """兼容SQLite返回无时区时间的情况，统一按UTC解释。"""
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
