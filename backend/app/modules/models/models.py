"""模型供应商与调用能力配置数据库模型。"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ModelConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """可供 Chat Session 绑定的服务端模型配置。"""

    __tablename__ = "model_configs"
    __table_args__ = (
        CheckConstraint(
            "provider_type in ('openai_compatible')",
            name="model_provider_type_valid",
        ),
        CheckConstraint(
            "execution_mode in ('direct', 'agent')",
            name="model_execution_mode_valid",
        ),
        CheckConstraint(
            "max_document_classification between 1 and 4",
            name="model_classification_valid",
        ),
        UniqueConstraint(
            "provider_type",
            "base_url",
            "model_id",
            name="uq_model_configs_provider_endpoint_model",
        ),
        Index(
            "uq_model_configs_single_default",
            "is_default",
            unique=True,
            sqlite_where=text("is_default = 1"),
            postgresql_where=text("is_default IS TRUE"),
        ),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    provider_type: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), nullable=False)
    model_id: Mapped[str] = mapped_column(String(255), nullable=False)
    api_key_ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    api_key_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="direct")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    supports_streaming: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    supports_tools: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    supports_thinking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_document_classification: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
