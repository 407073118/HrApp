"""文档与分块模型。"""

from __future__ import annotations

from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

EMBEDDING_DIMENSIONS = 1536
SQLITE_COMPATIBLE_VECTOR = Vector(EMBEDDING_DIMENSIONS).with_variant(JSON(), "sqlite")


class Document(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """原始文档及其权限元数据。"""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("classification between 1 and 4", name="document_classification_valid"),
    )

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    owner_user_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    classification: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    allowed_user_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    allowed_group_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    text_content: Mapped[str] = mapped_column(Text, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extraction_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    allow_external_llm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    chunks: Mapped[list[DocumentChunk]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.sequence",
    )


class DocumentChunk(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """文档分块及其可检索元数据。"""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "sequence",
            name="uq_document_chunks_document_sequence",
        ),
        CheckConstraint("sequence >= 0", name="document_chunk_sequence_nonnegative"),
        CheckConstraint(
            "start_offset >= 0 and end_offset >= start_offset",
            name="document_chunk_offsets_valid",
        ),
    )

    document_id: Mapped[Any] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    section_path: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(SQLITE_COMPATIBLE_VECTOR, nullable=True)

    document: Mapped[Document] = relationship(back_populates="chunks")
