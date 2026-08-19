"""内容模块共享的密级与读取权限工具。"""

from __future__ import annotations

import importlib
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, cast

from app.core.errors import AppError

# 统一采用整数等级，便于数据库查询直接比较。
CLASSIFICATION_LEVELS: dict[str, int] = {
    "internal": 10,
    "core": 20,
    "restricted": 30,
}

PUBLIC_BRIEF_STATUSES = frozenset({"published", "archived"})
PUBLIC_REPORT_STATUSES = frozenset({"published"})


def classification_to_level(classification: str) -> int:
    """将文本密级转换为可比较的整数等级。"""
    try:
        return CLASSIFICATION_LEVELS[classification]
    except KeyError as exc:
        raise AppError(
            code="CONTENT_CLASSIFICATION_INVALID",
            message="内容密级不合法，仅支持 internal、core、restricted",
            status_code=422,
            details={"classification": classification},
        ) from exc


def can_access_level(required_level: int, viewer_level: int) -> bool:
    """判断访问者密级是否满足阅读要求。"""
    return viewer_level >= required_level


def resolve_viewer_level(current_user: Any | None, default_level: int = 10) -> int:
    """从不同形态的用户对象中提取密级。

    认证模块尚未接入时，普通读取按 `internal` 级别处理。
    后续认证落地后，只要用户对象暴露常见字段之一即可复用这里的逻辑。
    """
    if current_user is None:
        return default_level

    if isinstance(current_user, Mapping):
        for key in ("classification_level", "clearance_level", "security_level", "viewer_level"):
            value = current_user.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value in CLASSIFICATION_LEVELS:
                return classification_to_level(value)
        classification = current_user.get("classification")
        if isinstance(classification, str) and classification in CLASSIFICATION_LEVELS:
            return classification_to_level(classification)
        return default_level

    for attr_name in ("classification_level", "clearance_level", "security_level", "viewer_level"):
        value = getattr(current_user, attr_name, None)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value in CLASSIFICATION_LEVELS:
            return classification_to_level(value)

    classification = getattr(current_user, "classification", None)
    if isinstance(classification, str) and classification in CLASSIFICATION_LEVELS:
        return classification_to_level(classification)
    return default_level


async def _fallback_current_user() -> None:
    """认证模块未接入时返回空用户。"""
    return None


def load_optional_current_user_dependency() -> Callable[[], Awaitable[Any | None]]:
    """动态加载认证依赖，避免内容模块在认证尚未落地时无法导入。"""
    try:
        module = importlib.import_module("app.modules.auth.dependencies")
    except ModuleNotFoundError:
        return _fallback_current_user

    dependency = getattr(module, "get_current_user", _fallback_current_user)
    return cast(Callable[[], Awaitable[Any | None]], dependency)
