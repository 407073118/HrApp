"""盘前早报数据库模型。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Brief(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """盘前早报。

    `payload` 存储结构化JSON，避免把板块、要点、风险全部压扁成纯文本，
    方便移动端直接按区块渲染。
    """

    __tablename__ = "briefs"
    __table_args__ = (
        CheckConstraint(
            "status in ('draft', 'reviewing', 'published', 'archived')",
            name="brief_status_valid",
        ),
        CheckConstraint(
            "classification_level in (10, 20, 30)",
            name="brief_classification_level_valid",
        ),
        CheckConstraint("version >= 1", name="brief_version_positive"),
        Index(
            "uq_imported_briefs_date_version",
            "brief_date",
            "version",
            unique=True,
            sqlite_where=text("source_sha256 IS NOT NULL"),
            postgresql_where=text("source_sha256 IS NOT NULL"),
        ),
        Index(
            "uq_imported_briefs_published_date",
            "brief_date",
            unique=True,
            sqlite_where=text("status = 'published' AND source_sha256 IS NOT NULL"),
            postgresql_where=text("status = 'published' AND source_sha256 IS NOT NULL"),
        ),
        Index(
            "uq_briefs_date_source_sha256",
            "brief_date",
            "source_sha256",
            unique=True,
            sqlite_where=text("source_sha256 IS NOT NULL"),
            postgresql_where=text("source_sha256 IS NOT NULL"),
        ),
    )

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    brief_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    source_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    classification: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    classification_level: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    author_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    publisher_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    archived_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    review_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archive_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
