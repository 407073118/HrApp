"""内容已读回执路由。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db_session
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.engagement.schemas import ContentReadReceiptRead, ContentResourceType
from app.modules.engagement.service import mark_resource_read

router = APIRouter(prefix="/read-receipts", tags=["已读状态"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
PrincipalDep = Annotated[AuthenticatedPrincipal, Depends(get_current_principal)]


@router.post(
    "/{resource_type}/{resource_id}",
    response_model=ContentReadReceiptRead,
    summary="标记内容已读",
)
async def mark_read(
    resource_type: ContentResourceType,
    resource_id: UUID,
    session: SessionDep,
    principal: PrincipalDep,
) -> ContentReadReceiptRead:
    """只允许对当前用户真实可见的内容写入已读回执。"""
    receipt = await mark_resource_read(
        session,
        principal=principal,
        resource_type=resource_type,
        resource_id=resource_id,
    )
    return ContentReadReceiptRead.model_validate(receipt)
