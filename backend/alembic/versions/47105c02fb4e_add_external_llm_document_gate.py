"""新增文档外部模型出境闸门

修订: 47105c02fb4e
前置: c669845f8161
创建时间: 2026-08-19 15:11:32.208098
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "47105c02fb4e"
down_revision: str | Sequence[str] | None = "c669845f8161"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """执行向前迁移。"""
    with op.batch_alter_table("documents", schema=None) as batch_op:
        # 旧文档一律默认禁止出境，再由合规人员逐篇开启。
        batch_op.add_column(
            sa.Column(
                "allow_external_llm",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
        batch_op.alter_column("allow_external_llm", server_default=None)


def downgrade() -> None:
    """回退本次迁移。"""
    with op.batch_alter_table("documents", schema=None) as batch_op:
        batch_op.drop_column("allow_external_llm")
