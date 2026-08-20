"""持久化日报原始文件元数据

Revision ID: 9f2b7d4f6c21
Revises: 82ce671f0d2a
Create Date: 2026-08-20 10:05:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9f2b7d4f6c21"
down_revision: str | None = "82ce671f0d2a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """为日报补充原始文件追溯字段。"""
    with op.batch_alter_table("briefs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("source_filename", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("source_storage_key", sa.String(length=512), nullable=True))
        batch_op.add_column(sa.Column("source_size_bytes", sa.Integer(), nullable=True))


def downgrade() -> None:
    """回退日报原始文件追溯字段。"""
    with op.batch_alter_table("briefs", schema=None) as batch_op:
        batch_op.drop_column("source_size_bytes")
        batch_op.drop_column("source_storage_key")
        batch_op.drop_column("source_filename")
