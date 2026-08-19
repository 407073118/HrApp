"""时间线数据库模型。"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TimelineEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """时间线事件。

    时间线以“展示给移动端的已发布事件”为中心，因此发布标记直接建模在事件表上，
    查询时无需再额外拼装发布记录。
    """

    __tablename__ = "timeline_events"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="timeline_time_range_valid"),
        CheckConstraint(
            "target_type is null or target_type in ('brief', 'report', 'document', 'external')",
            name="timeline_target_type_valid",
        ),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # 时间线可直接跳转到当日早报、研报、文档或外部信息源。
    target_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_url: Mapped[str | None] = mapped_column(String(2_048), nullable=True)
