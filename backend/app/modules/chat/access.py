"""聊天与检索模块的访问上下文。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Annotated

from fastapi import Depends

from app.core.errors import AppError
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal


class ClearanceLevel(IntEnum):
    """系统内统一的文档密级。"""

    PUBLIC = 1
    INTERNAL = 2
    CONFIDENTIAL = 3
    SECRET = 4

    @classmethod
    def from_value(cls, value: int | str | ClearanceLevel) -> ClearanceLevel:
        """把字符串、整数或枚举实例统一解析为密级枚举。"""
        if isinstance(value, cls):
            return value
        if isinstance(value, int):
            return cls(value)
        normalized = value.strip().lower()
        mapping = {
            "public": cls.PUBLIC,
            "internal": cls.INTERNAL,
            "confidential": cls.CONFIDENTIAL,
            "secret": cls.SECRET,
            "1": cls.PUBLIC,
            "2": cls.INTERNAL,
            "3": cls.CONFIDENTIAL,
            "4": cls.SECRET,
        }
        if normalized not in mapping:
            raise AppError(
                code="INVALID_CLEARANCE_LEVEL",
                message="访问密级参数不合法",
                status_code=400,
            )
        return mapping[normalized]


@dataclass(slots=True)
class AccessContext:
    """从请求头提取出的当前访问人上下文。"""

    user_id: str
    clearance: ClearanceLevel
    group_ids: set[str] = field(default_factory=set)


def build_access_context(principal: AuthenticatedPrincipal) -> AccessContext:
    """从真实认证主体构造访问上下文。"""
    return AccessContext(
        user_id=str(principal.user_id),
        clearance=resolve_clearance_level(principal),
        group_ids={role.strip() for role in principal.roles if role.strip()},
    )


async def get_access_context(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> AccessContext:
    """供不直接声明 principal 的依赖场景复用。"""
    return build_access_context(principal)


def resolve_clearance_level(principal: AuthenticatedPrincipal) -> ClearanceLevel:
    """把认证模块的 clearance 数值映射为文档模块密级。"""
    mapping = {
        10: ClearanceLevel.INTERNAL,
        20: ClearanceLevel.CONFIDENTIAL,
        30: ClearanceLevel.SECRET,
    }
    level = mapping.get(principal.clearance_level)
    if level is None:
        raise AppError(
            code="AUTH_INVALID_CLEARANCE_LEVEL",
            message="当前主体的密级配置不受文档模块支持",
            status_code=403,
            details={"clearance_level": principal.clearance_level},
        )
    return level
