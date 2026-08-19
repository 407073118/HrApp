"""认证模块API路由。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.rate_limit import RateLimiter, get_login_rate_limiter
from app.db.session import get_db_session
from app.modules.auth.dependencies import (
    get_auth_service,
    get_current_principal,
    require_permissions,
)
from app.modules.auth.schemas import (
    AuthenticatedPrincipal,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenPairResponse,
    UserActiveUpdate,
    UserCreate,
    UserListResponse,
    UserRead,
)
from app.modules.auth.services import AuthService, UserService

router = APIRouter(prefix="/auth", tags=["认证与权限"])
admin_router = APIRouter(prefix="/admin/users", tags=["用户管理"])
AuthServiceDependency = Annotated[AuthService, Depends(get_auth_service)]
PrincipalDependency = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]
LoginLimiterDependency = Annotated[RateLimiter, Depends(get_login_rate_limiter)]
UserManagerDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("user:manage")),
]
PageQuery = Annotated[int, Query(ge=1)]
PageSizeQuery = Annotated[int, Query(ge=1, le=100)]


def get_user_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UserService:
    """按请求构建内部用户管理服务。"""
    return UserService(session=session, settings=settings)


UserServiceDependency = Annotated[UserService, Depends(get_user_service)]


@router.post("/login", response_model=TokenPairResponse, summary="用户登录")
async def login(
    payload: LoginRequest,
    auth_service: AuthServiceDependency,
    request: Request,
    login_limiter: LoginLimiterDependency,
) -> TokenPairResponse:
    """校验内部账号密码并返回访问令牌与刷新令牌。"""
    client_ip = request.client.host if request.client is not None else "unknown"
    # IP维度防止单端点爆破，账号维度防止攻击者不断更换出口IP。
    await login_limiter.enforce(f"ip:{client_ip}")
    await login_limiter.enforce(f"username:{payload.username}")
    tokens = await auth_service.authenticate(username=payload.username, password=payload.password)
    return TokenPairResponse.model_validate(tokens.model_dump())


@router.post("/refresh", response_model=TokenPairResponse, summary="刷新访问令牌")
async def refresh_token(
    payload: RefreshRequest,
    auth_service: AuthServiceDependency,
) -> TokenPairResponse:
    """使用一次性刷新令牌轮换出新的会话。"""
    tokens = await auth_service.refresh_session(payload.refresh_token)
    return TokenPairResponse.model_validate(tokens.model_dump())


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="注销当前会话")
async def logout(
    payload: LogoutRequest,
    principal: PrincipalDependency,
    auth_service: AuthServiceDependency,
) -> Response:
    """撤销当前用户提供的刷新令牌。"""
    await auth_service.revoke_refresh_token(
        refresh_token=payload.refresh_token,
        user_id=principal.user_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserRead, summary="获取当前用户")
async def read_me(
    principal: PrincipalDependency,
    auth_service: AuthServiceDependency,
) -> UserRead:
    """返回访问令牌对应用户的最新资料和权限。"""
    return await auth_service.get_current_user_snapshot(principal.user_id)


@admin_router.post("", response_model=UserRead, status_code=201, summary="创建内部用户")
async def create_internal_user(
    payload: UserCreate,
    _principal: UserManagerDep,
    user_service: UserServiceDependency,
) -> UserRead:
    """只允许用户管理员创建内部账号，不提供公开注册。"""
    return await user_service.create_user(payload)


@admin_router.get("", response_model=UserListResponse, summary="分页列出内部用户")
async def list_internal_users(
    _principal: UserManagerDep,
    user_service: UserServiceDependency,
    page: PageQuery = 1,
    page_size: PageSizeQuery = 50,
) -> UserListResponse:
    """返回已创建的内部用户和最新权限快照。"""
    return await user_service.list_users(page=page, page_size=page_size)


@admin_router.patch(
    "/{user_id}/active",
    response_model=UserRead,
    summary="启用或停用内部用户",
)
async def update_internal_user_active_state(
    user_id: UUID,
    payload: UserActiveUpdate,
    principal: UserManagerDep,
    user_service: UserServiceDependency,
) -> UserRead:
    """更新账号启用状态，并防止管理员误停用自己。"""
    if user_id == principal.user_id and not payload.is_active:
        raise AppError(
            code="AUTH_SELF_DISABLE_FORBIDDEN",
            message="不能停用当前登录的管理员账号",
            status_code=409,
        )
    return await user_service.set_user_active(user_id, is_active=payload.is_active)
