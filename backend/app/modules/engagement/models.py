"""用户内容已读回执模型。"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPrimaryKeyMixin, utc_now


class ContentReadReceipt(UUIDPrimaryKeyMixin, Base):
    """记录某用户最后一次阅读某项内容的时间。"""

    __tablename__ = "content_read_receipts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "resource_type",
            "resource_id",
            name="uq_content_read_receipts_user_resource",
        ),
        CheckConstraint(
            "resource_type in ('brief', 'report', 'timeline', 'document')",
            name="resource_type_valid",
        ),
        Index("ix_content_read_receipts_user_type", "user_id", "resource_type"),
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth_users.id", ondelete="CASCADE"),
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
