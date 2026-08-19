"""审计查询接口Schema。"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AuditLogRead(BaseModel):
    """对合规人员返回的单条审计记录。"""

    id: UUID
    user_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    status: str
    request_id: str | None
    ip_address: str | None
    user_agent: str | None
    metadata: dict[str, Any]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    """分页审计记录。"""

    items: list[AuditLogRead]
    total: int
    page: int
    page_size: int
