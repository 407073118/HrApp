"""初始化RBAC与管理员测试。"""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bootstrap import DEFAULT_ROLE_PERMISSIONS, create_initial_admin, seed_default_rbac
from app.core.config import Settings
from app.db.base import Base
from app.db.session import DatabaseManager
from app.modules.auth.models import Permission, Role, User


@pytest.fixture
async def bootstrap_session(test_settings: Settings) -> AsyncIterator[AsyncSession]:
    """为初始化测试创建独立数据库。"""
    database = DatabaseManager(test_settings)
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.session_factory() as session:
        yield session
    await database.dispose()


async def test_rbac_seed_is_idempotent_and_admin_uses_role_permissions(
    bootstrap_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """重复初始化不得产生重复角色或权限，管理员权限应来自角色。"""
    await seed_default_rbac(bootstrap_session)
    await seed_default_rbac(bootstrap_session)
    user = await create_initial_admin(
        bootstrap_session,
        settings=test_settings,
        username="admin",
        password="CorrectPassword123!",
        full_name="合润管理员",
    )

    role_count = await bootstrap_session.scalar(select(func.count()).select_from(Role))
    permission_count = await bootstrap_session.scalar(select(func.count()).select_from(Permission))
    stored_user = await bootstrap_session.scalar(select(User).where(User.username == "admin"))

    assert role_count == len(DEFAULT_ROLE_PERMISSIONS)
    assert permission_count == len(set().union(*DEFAULT_ROLE_PERMISSIONS.values()))
    assert stored_user is not None
    assert user.username == "admin"
    assert user.clearance_level == 30
    assert user.roles == ["admin"]
    assert user.permissions == sorted(DEFAULT_ROLE_PERMISSIONS["admin"])
    assert stored_user.permissions == []
