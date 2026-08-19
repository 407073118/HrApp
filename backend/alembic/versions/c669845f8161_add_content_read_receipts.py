"""新增内容已读回执

修订: c669845f8161
前置: f388c5b00ad1
创建时间: 2026-08-19 14:45:07.595870
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c669845f8161"
down_revision: str | Sequence[str] | None = "f388c5b00ad1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """执行向前迁移。"""
    op.create_table(
        "content_read_receipts",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("resource_type", sa.String(length=32), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "resource_type in ('brief', 'report', 'timeline', 'document')",
            name=op.f("ck_content_read_receipts_resource_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["auth_users.id"],
            name=op.f("fk_content_read_receipts_user_id_auth_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_read_receipts")),
        sa.UniqueConstraint(
            "user_id", "resource_type", "resource_id", name="uq_content_read_receipts_user_resource"
        ),
    )
    with op.batch_alter_table("content_read_receipts", schema=None) as batch_op:
        batch_op.create_index(
            "ix_content_read_receipts_user_type", ["user_id", "resource_type"], unique=False
        )


def downgrade() -> None:
    """回退本次迁移。"""
    with op.batch_alter_table("content_read_receipts", schema=None) as batch_op:
        batch_op.drop_index("ix_content_read_receipts_user_type")

    op.drop_table("content_read_receipts")
