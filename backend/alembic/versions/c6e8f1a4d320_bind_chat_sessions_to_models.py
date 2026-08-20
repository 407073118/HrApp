"""聊天会话绑定模型配置。

Revision ID: c6e8f1a4d320
Revises: b4d7a9c2e510
Create Date: 2026-08-20 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c6e8f1a4d320"
down_revision: str | None = "b4d7a9c2e510"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """为已有会话增加可空模型外键，保持历史数据兼容。"""
    with op.batch_alter_table("chat_sessions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("model_config_id", sa.Uuid(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_chat_sessions_model_config_id"),
            ["model_config_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            batch_op.f("fk_chat_sessions_model_config_id_model_configs"),
            "model_configs",
            ["model_config_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    """移除会话模型绑定。"""
    with op.batch_alter_table("chat_sessions", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_chat_sessions_model_config_id_model_configs"),
            type_="foreignkey",
        )
        batch_op.drop_index(batch_op.f("ix_chat_sessions_model_config_id"))
        batch_op.drop_column("model_config_id")
