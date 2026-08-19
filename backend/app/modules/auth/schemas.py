"""认证与RBAC模块Pydantic模型。"""

from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalize_name(value: str) -> str:
    """统一清洗角色名、权限名和用户名。"""
    normalized = value.strip().lower()
    if not normalized:
        raise ValueError("名称不能为空")
    return normalized


class LoginRequest(BaseModel):
    """登录请求。"""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        """用户名统一按小写匹配，避免大小写绕过。"""
        return _normalize_name(value)


class RefreshRequest(BaseModel):
    """刷新访问令牌请求。"""

    refresh_token: str = Field(min_length=32, max_length=512)


class LogoutRequest(BaseModel):
    """注销请求。"""

    refresh_token: str = Field(min_length=32, max_length=512)


class UserCreate(BaseModel):
    """内部用户创建命令。"""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=12, max_length=256)
    full_name: str | None = Field(default=None, max_length=128)
    clearance_level: int = Field(default=10)
    role_names: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        """内部用户统一使用小写用户名存储。"""
        return _normalize_name(value)

    @field_validator("role_names", "permissions")
    @classmethod
    def normalize_name_list(cls, values: list[str]) -> list[str]:
        """对角色和权限列表做去重与清洗。"""
        normalized_values: list[str] = []
        seen: set[str] = set()
        for value in values:
            normalized = _normalize_name(value)
            if normalized not in seen:
                normalized_values.append(normalized)
                seen.add(normalized)
        return normalized_values

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        """姓名仅做首尾清理，空串视为未提供。"""
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @field_validator("clearance_level")
    @classmethod
    def validate_clearance_level(cls, value: int) -> int:
        """仅允许约定密级，便于后续文档与研报统一授权。"""
        if value not in {10, 20, 30}:
            raise ValueError("clearance_level 仅允许 10、20、30")
        return value


class UserRead(BaseModel):
    """返回给前端的用户信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    full_name: str | None
    clearance_level: int
    is_active: bool
    roles: list[str]
    permissions: list[str]


class UserActiveUpdate(BaseModel):
    """管理员启用或停用内部账号的请求。"""

    is_active: bool


class UserListResponse(BaseModel):
    """内部用户分页列表。"""

    items: list[UserRead]
    total: int
    page: int
    page_size: int


class TokenPairResponse(BaseModel):
    """登录或刷新成功后的令牌响应。"""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105 - 协议常量，不是密钥
    expires_in: int
    user: UserRead


class TokenClaims(BaseModel):
    """访问令牌声明。"""

    sub: str
    jti: str
    type: str
    exp: int
    iat: int
    iss: str
    aud: str

    @field_validator("type")
    @classmethod
    def ensure_access_type(cls, value: str) -> str:
        """当前模块只接受访问令牌声明。"""
        if value != "access":
            raise ValueError("令牌类型错误")
        return value


class SessionTokens(BaseModel):
    """服务层内部返回的会话令牌。"""

    access_token: str
    refresh_token: str
    expires_in: int
    user: UserRead


class AuthenticatedPrincipal(BaseModel):
    """鉴权依赖构造出的当前主体。"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    user_id: UUID
    username: str
    is_active: bool
    clearance_level: int
    permissions: set[str]
    roles: list[str]

    @classmethod
    def from_user_payload(
        cls,
        *,
        user_id: UUID,
        username: str,
        is_active: bool,
        clearance_level: int,
        permissions: set[str],
        roles: list[str],
    ) -> Self:
        """把数据库中的用户状态转换为权限检查所需的最小主体。"""
        return cls(
            user_id=user_id,
            username=username,
            is_active=is_active,
            clearance_level=clearance_level,
            permissions=permissions,
            roles=roles,
        )
