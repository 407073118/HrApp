"""已读回执的权限校验与幂等写入服务。"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.base import utc_now
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.briefs.services import BriefService
from app.modules.chat.access import build_access_context
from app.modules.documents.service import DocumentService
from app.modules.engagement.models import ContentReadReceipt
from app.modules.engagement.schemas import ContentResourceType
from app.modules.reports.services import ReportService
from app.modules.timeline.models import TimelineEvent

_REQUIRED_PERMISSIONS: dict[ContentResourceType, str] = {
    "brief": "brief:read",
    "report": "report:read",
    "timeline": "timeline:read",
    "document": "document:read",
}


async def _ensure_resource_visible(
    session: AsyncSession,
    *,
    principal: AuthenticatedPrincipal,
    resource_type: ContentResourceType,
    resource_id: UUID,
) -> None:
    """在写已读前确认用户确实有权阅读目标内容。"""
    required_permission = _REQUIRED_PERMISSIONS[resource_type]
    if required_permission not in principal.permissions:
        raise AppError(
            code="AUTH_INSUFFICIENT_PERMISSIONS",
            message="当前用户缺少阅读该内容的权限",
            status_code=403,
            details={"missing_permissions": [required_permission]},
        )

    if resource_type == "brief":
        await BriefService(session).get_brief(
            resource_id,
            viewer_level=principal.clearance_level,
        )
        return
    if resource_type == "report":
        await ReportService(session).get_report(
            resource_id,
            viewer_level=principal.clearance_level,
        )
        return
    if resource_type == "document":
        await DocumentService(session).get_document(
            document_id=resource_id,
            access=build_access_context(principal),
        )
        return

    timeline_event = await session.scalar(
        select(TimelineEvent).where(
            TimelineEvent.id == resource_id,
            TimelineEvent.is_published.is_(True),
        )
    )
    if timeline_event is None:
        raise AppError(
            code="TIMELINE_EVENT_NOT_FOUND",
            message="时间线事件不存在",
            status_code=404,
        )


async def mark_resource_read(
    session: AsyncSession,
    *,
    principal: AuthenticatedPrincipal,
    resource_type: ContentResourceType,
    resource_id: UUID,
) -> ContentReadReceipt:
    """校验内容可见性并幂等记录最后阅读时间。"""
    await _ensure_resource_visible(
        session,
        principal=principal,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    receipt = await session.scalar(
        select(ContentReadReceipt).where(
            ContentReadReceipt.user_id == principal.user_id,
            ContentReadReceipt.resource_type == resource_type,
            ContentReadReceipt.resource_id == resource_id,
        )
    )
    if receipt is None:
        receipt = ContentReadReceipt(
            user_id=principal.user_id,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        session.add(receipt)
    else:
        receipt.read_at = utc_now()

    await session.commit()
    await session.refresh(receipt)
    return receipt
