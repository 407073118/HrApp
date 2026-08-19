"""研报数据库模型。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Report(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """研报实体。"""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("status in ('draft', 'published')", name="report_status_valid"),
        CheckConstraint(
            "classification_level in (10, 20, 30)",
            name="report_classification_level_valid",
        ),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    classification: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    classification_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    author_id: Mapped[str] = mapped_column(String(64), nullable=False)
    publisher_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
