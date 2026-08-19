"""串行化日报导入版本。

Revision ID: 82ce671f0d2a
Revises: 47105c02fb4e
Create Date: 2026-08-19 18:15:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "82ce671f0d2a"
down_revision: str | None = "47105c02fb4e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """增加来源哈希，并从数据库层保证单日版本与发布态唯一。"""
    op.add_column("briefs", sa.Column("source_sha256", sa.String(length=64), nullable=True))
    op.create_index(
        "uq_imported_briefs_date_version",
        "briefs",
        ["brief_date", "version"],
        unique=True,
        sqlite_where=sa.text("source_sha256 IS NOT NULL"),
        postgresql_where=sa.text("source_sha256 IS NOT NULL"),
    )
    op.create_index(
        "uq_imported_briefs_published_date",
        "briefs",
        ["brief_date"],
        unique=True,
        sqlite_where=sa.text("status = 'published' AND source_sha256 IS NOT NULL"),
        postgresql_where=sa.text("status = 'published' AND source_sha256 IS NOT NULL"),
    )
    op.create_index(
        "uq_briefs_date_source_sha256",
        "briefs",
        ["brief_date", "source_sha256"],
        unique=True,
        sqlite_where=sa.text("source_sha256 IS NOT NULL"),
        postgresql_where=sa.text("source_sha256 IS NOT NULL"),
    )


def downgrade() -> None:
    """移除导入串行化约束和来源哈希。"""
    op.drop_index("uq_briefs_date_source_sha256", table_name="briefs")
    op.drop_index("uq_imported_briefs_published_date", table_name="briefs")
    op.drop_index("uq_imported_briefs_date_version", table_name="briefs")
    op.drop_column("briefs", "source_sha256")
