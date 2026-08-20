"""模型配置管理与 Chat 模型目录路由。"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.models.credentials import ModelCredentialCipher
from app.modules.models.schemas import (
    AvailableModelListResponse,
    ModelConfigCreate,
    ModelConfigListResponse,
    ModelConfigRead,
    ModelConfigUpdate,
)
from app.modules.models.service import ModelConfigService

admin_router = APIRouter(prefix="/admin/models", tags=["模型管理"])
chat_models_router = APIRouter(prefix="/chat/models", tags=["聊天模型"])
SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
ModelManagerDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("model:manage")),
]
ChatUserDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("chat:use")),
]


def _service(session: AsyncSession, settings: Settings) -> ModelConfigService:
    """按请求构造模型配置服务。"""
    return ModelConfigService(session, cipher=ModelCredentialCipher(settings))


@admin_router.post(
    "",
    response_model=ModelConfigRead,
    status_code=status.HTTP_201_CREATED,
    summary="创建模型配置",
)
async def create_model_config(
    payload: ModelConfigCreate,
    session: SessionDep,
    settings: SettingsDep,
    _principal: ModelManagerDep,
) -> ModelConfigRead:
    """创建加密凭据模型配置。"""
    return await _service(session, settings).create(payload)


@admin_router.get("", response_model=ModelConfigListResponse, summary="列出模型配置")
async def list_model_configs(
    session: SessionDep,
    settings: SettingsDep,
    _principal: ModelManagerDep,
) -> ModelConfigListResponse:
    """返回管理员可见的脱敏模型配置。"""
    return await _service(session, settings).list()


@admin_router.get(
    "/{config_id}",
    response_model=ModelConfigRead,
    summary="读取模型配置",
)
async def get_model_config(
    config_id: UUID,
    session: SessionDep,
    settings: SettingsDep,
    _principal: ModelManagerDep,
) -> ModelConfigRead:
    """读取单个脱敏模型配置。"""
    record = await _service(session, settings).require(config_id)
    return ModelConfigRead.model_validate(record)


@admin_router.patch(
    "/{config_id}",
    response_model=ModelConfigRead,
    summary="更新模型配置",
)
async def update_model_config(
    config_id: UUID,
    payload: ModelConfigUpdate,
    session: SessionDep,
    settings: SettingsDep,
    _principal: ModelManagerDep,
) -> ModelConfigRead:
    """更新模型参数或替换加密 API Key。"""
    return await _service(session, settings).update(config_id, payload)


@chat_models_router.get(
    "",
    response_model=AvailableModelListResponse,
    summary="列出 Chat 可用模型",
)
async def list_available_chat_models(
    session: SessionDep,
    settings: SettingsDep,
    _principal: ChatUserDep,
) -> AvailableModelListResponse:
    """只返回启用模型的安全展示字段。"""
    return await _service(session, settings).list_available()
