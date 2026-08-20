"""初始角色、权限与首个管理员的安全引导服务。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.auth.models import Permission, Role, User
from app.modules.auth.schemas import UserCreate, UserRead
from app.modules.auth.services import UserService

# 权限字符串是后端接口和运维角色之间的稳定合约。
_ALL_PERMISSIONS = {
    "home:read",
    "model:manage",
    "timeline:read",
    "timeline:write",
    "brief:read",
    "brief:write",
    "brief:edit:any",
    "brief:review",
    "brief:review:any",
    "brief:publish",
    "report:read",
    "report:write",
    "report:edit:any",
    "report:review",
    "report:publish",
    "document:read",
    "document:write",
    "document:delete:any",
    "document:externalize",
    "chat:use",
    "audit:read",
    "user:manage",
}

DEFAULT_ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": set(_ALL_PERMISSIONS),
    "portfolio_manager": {
        "home:read",
        "timeline:read",
        "timeline:write",
        "brief:read",
        "brief:write",
        "brief:edit:any",
        "brief:review",
        "brief:review:any",
        "brief:publish",
        "report:read",
        "report:write",
        "report:edit:any",
        "report:review",
        "report:publish",
        "document:read",
        "document:write",
        "document:delete:any",
        "document:externalize",
        "chat:use",
    },
    "researcher": {
        "home:read",
        "timeline:read",
        "brief:read",
        "brief:write",
        "report:read",
        "report:write",
        "document:read",
        "document:write",
        "chat:use",
    },
    "compliance": {
        "home:read",
        "timeline:read",
        "brief:read",
        "report:read",
        "document:read",
        "audit:read",
    },
    "viewer": {
        "home:read",
        "timeline:read",
        "brief:read",
        "report:read",
        "document:read",
        "chat:use",
    },
}


async def seed_default_rbac(session: AsyncSession) -> None:
    """幂等创建并同步默认角色权限。"""
    permission_names = sorted(set().union(*DEFAULT_ROLE_PERMISSIONS.values()))
    existing_permissions = list(
        (
            await session.scalars(select(Permission).where(Permission.name.in_(permission_names)))
        ).all()
    )
    permissions_by_name = {item.name: item for item in existing_permissions}
    for permission_name in permission_names:
        if permission_name not in permissions_by_name:
            permission = Permission(name=permission_name)
            session.add(permission)
            permissions_by_name[permission_name] = permission
    await session.flush()

    role_names = sorted(DEFAULT_ROLE_PERMISSIONS)
    existing_roles = list(
        (
            await session.scalars(
                select(Role)
                .options(selectinload(Role.permissions))
                .where(Role.name.in_(role_names))
            )
        ).all()
    )
    roles_by_name = {item.name: item for item in existing_roles}
    for role_name in role_names:
        role = roles_by_name.get(role_name)
        if role is None:
            role = Role(name=role_name)
            session.add(role)
            roles_by_name[role_name] = role
        # 以代码中的角色合约为准精确同步，同时移除已废弃权限。
        role.permissions = [
            permissions_by_name[name] for name in sorted(DEFAULT_ROLE_PERMISSIONS[role_name])
        ]

    await session.commit()


async def create_initial_admin(
    session: AsyncSession,
    *,
    settings: Settings,
    username: str,
    password: str,
    full_name: str | None = None,
) -> UserRead:
    """创建唯一的初始管理员，不会静默覆盖已有口令。"""
    normalized_username = username.strip().lower()
    existing_user = await session.scalar(select(User).where(User.username == normalized_username))
    if existing_user is not None:
        raise AppError(
            code="BOOTSTRAP_ADMIN_ALREADY_EXISTS",
            message="该管理员账号已存在，初始化命令不会重置密码",
            status_code=409,
        )

    await seed_default_rbac(session)
    service = UserService(session=session, settings=settings)
    return await service.create_user(
        UserCreate(
            username=normalized_username,
            password=password,
            full_name=full_name,
            clearance_level=30,
            role_names=["admin"],
        )
    )
