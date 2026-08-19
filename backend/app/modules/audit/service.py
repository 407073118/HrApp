"""审计日志的脱敏与写入服务。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from enum import Enum
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.model import AuditLog
from app.modules.audit.schemas import AuditLogListResponse, AuditLogRead

_REDACTED = "[REDACTED]"
_SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "token",
    "secret",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "credential",
)
_MAX_DEPTH = 8
_MAX_COLLECTION_ITEMS = 100
_MAX_TEXT_LENGTH = 2_000


def _is_sensitive_key(key: str) -> bool:
    """按键名识别不应进入审计库的敏感字段。"""
    normalized = key.casefold().replace("-", "_")
    return any(part in normalized for part in _SENSITIVE_KEY_PARTS)


def _to_safe_value(value: Any, *, depth: int) -> Any:
    """递归转换为可JSON序列化、长度受控的值。"""
    if depth >= _MAX_DEPTH:
        return "[TRUNCATED_DEPTH]"
    if isinstance(value, Mapping):
        result: dict[str, Any] = {}
        for index, (raw_key, raw_value) in enumerate(value.items()):
            if index >= _MAX_COLLECTION_ITEMS:
                result["__truncated__"] = True
                break
            key = str(raw_key)
            result[key] = (
                _REDACTED if _is_sensitive_key(key) else _to_safe_value(raw_value, depth=depth + 1)
            )
        return result
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        items = list(value[:_MAX_COLLECTION_ITEMS])
        return [_to_safe_value(item, depth=depth + 1) for item in items]
    if isinstance(value, bytes | bytearray):
        return f"[BINARY:{len(value)}]"
    if isinstance(value, str):
        return value[:_MAX_TEXT_LENGTH]
    if isinstance(value, datetime | date | UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if value is None or isinstance(value, bool | int | float):
        return value
    return str(value)[:_MAX_TEXT_LENGTH]


def sanitize_audit_metadata(metadata: Mapping[str, Any] | None) -> dict[str, Any]:
    """递归脱敏并限制审计元数据大小。"""
    if metadata is None:
        return {}
    safe = _to_safe_value(metadata, depth=0)
    # 顶层输入已被限定为Mapping，递归转换后仍然是字典。
    return cast(dict[str, Any], safe)


async def record_audit(
    session: AsyncSession,
    *,
    action: str,
    resource_type: str,
    user_id: UUID | None = None,
    resource_id: str | None = None,
    status: str = "success",
    request_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> AuditLog:
    """在当前事务中追加审计记录，由调用方统一提交事务。"""
    entry = AuditLog(
        action=action,
        resource_type=resource_type,
        user_id=user_id,
        resource_id=resource_id,
        status=status,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent[:1_000] if user_agent else None,
        metadata_json=sanitize_audit_metadata(metadata),
    )
    session.add(entry)
    await session.flush()
    return entry


async def list_audit_logs(
    session: AsyncSession,
    *,
    user_id: UUID | None = None,
    action: str | None = None,
    status: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
) -> AuditLogListResponse:
    """根据可组合条件分页查询只追加审计日志。"""
    filters = []
    if user_id is not None:
        filters.append(AuditLog.user_id == user_id)
    if action:
        filters.append(AuditLog.action == action.strip().upper())
    if status:
        filters.append(AuditLog.status == status.strip().lower())
    if created_from is not None:
        filters.append(AuditLog.created_at >= created_from)
    if created_to is not None:
        filters.append(AuditLog.created_at <= created_to)

    total_statement = select(func.count()).select_from(AuditLog).where(*filters)
    data_statement = (
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    total = int((await session.scalar(total_statement)) or 0)
    rows = list((await session.scalars(data_statement)).all())
    return AuditLogListResponse(
        items=[
            AuditLogRead(
                id=row.id,
                user_id=row.user_id,
                action=row.action,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                status=row.status,
                request_id=row.request_id,
                ip_address=row.ip_address,
                user_agent=row.user_agent,
                metadata=row.metadata_json,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
