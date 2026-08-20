"""新增服务端模型配置表。

Revision ID: b4d7a9c2e510
Revises: 9f2b7d4f6c21
Create Date: 2026-08-20 10:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b4d7a9c2e510"
down_revision: str | None = "9f2b7d4f6c21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建模型配置和唯一默认模型约束。"""
    op.create_table(
        "model_configs",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("provider_type", sa.String(length=32), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=False),
        sa.Column("model_id", sa.String(length=255), nullable=False),
        sa.Column("api_key_ciphertext", sa.Text(), nullable=False),
        sa.Column("api_key_hint", sa.String(length=32), nullable=False),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("supports_streaming", sa.Boolean(), nullable=False),
        sa.Column("supports_tools", sa.Boolean(), nullable=False),
        sa.Column("supports_thinking", sa.Boolean(), nullable=False),
        sa.Column("max_document_classification", sa.Integer(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "execution_mode in ('direct', 'agent')",
            name=op.f("ck_model_configs_model_execution_mode_valid"),
        ),
        sa.CheckConstraint(
            "max_document_classification between 1 and 4",
            name=op.f("ck_model_configs_model_classification_valid"),
        ),
        sa.CheckConstraint(
            "provider_type in ('openai_compatible')",
            name=op.f("ck_model_configs_model_provider_type_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_configs")),
        sa.UniqueConstraint("name", name=op.f("uq_model_configs_name")),
        sa.UniqueConstraint(
            "provider_type",
            "base_url",
            "model_id",
            name="uq_model_configs_provider_endpoint_model",
        ),
    )
    op.create_index(
        op.f("ix_model_configs_is_enabled"),
        "model_configs",
        ["is_enabled"],
        unique=False,
    )
    op.create_index(
        op.f("ix_model_configs_is_default"),
        "model_configs",
        ["is_default"],
        unique=False,
    )
    op.create_index(
        "uq_model_configs_single_default",
        "model_configs",
        ["is_default"],
        unique=True,
        sqlite_where=sa.text("is_default = 1"),
        postgresql_where=sa.text("is_default IS TRUE"),
    )


def downgrade() -> None:
    """移除模型配置表。"""
    op.drop_index("uq_model_configs_single_default", table_name="model_configs")
    op.drop_index(op.f("ix_model_configs_is_default"), table_name="model_configs")
    op.drop_index(op.f("ix_model_configs_is_enabled"), table_name="model_configs")
    op.drop_table("model_configs")
