"""认证模块FastAPI依赖。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.auth.services import AuthService

bearer_scheme = HTTPBearer(auto_error=False)
DbSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentSettings = Annotated[Settings, Depends(get_settings)]
BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


def get_auth_service(
    session: DbSession,
    settings: CurrentSettings,
) -> AuthService:
    """按请求构建认证服务。"""
    return AuthService(session=session, settings=settings)


async def get_current_principal(
    request: Request,
    credentials: BearerCredentials,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthenticatedPrincipal:
    """解析访问令牌并加载数据库中的最新用户状态。"""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppError(
            code="AUTH_MISSING_ACCESS_TOKEN",
            message="缺少访问令牌",
            status_code=401,
        )

    user_id = auth_service.decode_access_token(credentials.credentials)
    user = await auth_service.load_active_user(user_id)
    principal = AuthenticatedPrincipal.from_user_payload(
        user_id=user.id,
        username=user.username,
        is_active=user.is_active,
        clearance_level=user.clearance_level,
        permissions=auth_service.collect_permission_names(user),
        roles=sorted(role.name for role in user.roles),
    )
    # 供请求结束后的统一审计中间件关联真实用户。
    request.state.principal = principal
    return principal


def require_permissions(
    *required_permissions: str,
) -> Callable[[AuthenticatedPrincipal], Awaitable[AuthenticatedPrincipal]]:
    """声明需要的权限集合。"""

    normalized_permissions = {
        permission.strip().lower() for permission in required_permissions if permission
    }

    async def dependency(
        principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    ) -> AuthenticatedPrincipal:
        """在进入受保护逻辑前做权限交集校验。"""
        missing_permissions = sorted(normalized_permissions - principal.permissions)
        if missing_permissions:
            raise AppError(
                code="AUTH_INSUFFICIENT_PERMISSIONS",
                message="当前用户缺少所需权限",
                status_code=403,
                details={"missing_permissions": missing_permissions},
            )
        return principal

    return dependency
