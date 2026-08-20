"""模型配置管理服务。"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.models.credentials import ModelCredentialCipher
from app.modules.models.models import ModelConfig
from app.modules.models.schemas import (
    AvailableModelListResponse,
    AvailableModelRead,
    ModelConfigCreate,
    ModelConfigListResponse,
    ModelConfigRead,
    ModelConfigUpdate,
)


class ModelConfigService:
    """维护模型配置、唯一默认模型与加密凭据。"""

    def __init__(self, session: AsyncSession, *, cipher: ModelCredentialCipher) -> None:
        self.session = session
        self.cipher = cipher

    async def create(self, payload: ModelConfigCreate) -> ModelConfigRead:
        """创建模型配置；首个启用模型自动成为默认。"""
        has_default = await self.session.scalar(
            select(ModelConfig.id).where(ModelConfig.is_default.is_(True)).limit(1)
        )
        selectable = (
            payload.is_enabled and payload.execution_mode == "direct" and payload.supports_streaming
        )
        if payload.is_default and not selectable:
            raise AppError(
                code="MODEL_DEFAULT_UNAVAILABLE",
                message="只有已启用的直接流式模型才能设为默认",
                status_code=409,
            )
        should_default = payload.is_default or (selectable and has_default is None)
        if should_default:
            await self._clear_default()
        record = ModelConfig(
            name=payload.name.strip(),
            provider_type=payload.provider_type,
            base_url=str(payload.base_url).rstrip("/"),
            model_id=payload.model_id.strip(),
            api_key_ciphertext=self.cipher.encrypt(payload.api_key.strip()),
            api_key_hint=self.cipher.mask(payload.api_key.strip()),
            execution_mode=payload.execution_mode,
            is_enabled=payload.is_enabled,
            is_default=should_default,
            supports_streaming=payload.supports_streaming,
            supports_tools=payload.supports_tools,
            supports_thinking=payload.supports_thinking,
            max_document_classification=payload.max_document_classification,
        )
        self.session.add(record)
        await self._commit_or_conflict()
        await self.session.refresh(record)
        return self._to_read(record)

    async def update(self, config_id: UUID, payload: ModelConfigUpdate) -> ModelConfigRead:
        """更新模型配置，并保护唯一默认模型可用性。"""
        record = await self.require(config_id)
        if record.is_default and payload.is_enabled is False:
            raise AppError(
                code="MODEL_DEFAULT_DISABLE_FORBIDDEN",
                message="请先设置新的默认模型，再停用当前默认模型",
                status_code=409,
            )
        if record.is_default and payload.is_default is False:
            raise AppError(
                code="MODEL_DEFAULT_UNSET_FORBIDDEN",
                message="请直接将另一个模型设为默认",
                status_code=409,
            )
        if record.is_default and payload.supports_streaming is False:
            raise AppError(
                code="MODEL_DEFAULT_STREAMING_REQUIRED",
                message="请先设置新的默认模型，再关闭当前模型的流式能力",
                status_code=409,
            )
        if payload.is_default:
            if payload.is_enabled is False or (
                payload.is_enabled is None and not record.is_enabled
            ):
                raise AppError(
                    code="MODEL_DEFAULT_DISABLED",
                    message="停用模型不能设置为默认",
                    status_code=409,
                )
            if payload.supports_streaming is False or (
                payload.supports_streaming is None and not record.supports_streaming
            ):
                raise AppError(
                    code="MODEL_DEFAULT_STREAMING_REQUIRED",
                    message="默认聊天模型必须支持流式输出",
                    status_code=409,
                )
            await self._clear_default()

        for field in (
            "name",
            "model_id",
            "execution_mode",
            "is_enabled",
            "is_default",
            "supports_streaming",
            "supports_tools",
            "supports_thinking",
            "max_document_classification",
        ):
            value = getattr(payload, field)
            if value is not None:
                setattr(record, field, value.strip() if isinstance(value, str) else value)
        if payload.base_url is not None:
            record.base_url = str(payload.base_url).rstrip("/")
        if payload.api_key is not None:
            api_key = payload.api_key.strip()
            record.api_key_ciphertext = self.cipher.encrypt(api_key)
            record.api_key_hint = self.cipher.mask(api_key)
        await self._commit_or_conflict()
        await self.session.refresh(record)
        return self._to_read(record)

    async def require(self, config_id: UUID) -> ModelConfig:
        """读取模型配置，不存在则返回 404。"""
        record = await self.session.get(ModelConfig, config_id)
        if record is None:
            raise AppError(
                code="MODEL_CONFIG_NOT_FOUND",
                message="模型配置不存在",
                status_code=404,
            )
        return record

    async def get_default(self) -> ModelConfig:
        """返回当前启用的默认模型。"""
        record = await self.session.scalar(
            select(ModelConfig).where(
                ModelConfig.is_default.is_(True),
                ModelConfig.is_enabled.is_(True),
                ModelConfig.execution_mode == "direct",
                ModelConfig.supports_streaming.is_(True),
            )
        )
        if record is None:
            raise AppError(
                code="MODEL_DEFAULT_NOT_CONFIGURED",
                message="尚未配置可用的默认模型",
                status_code=503,
            )
        return record

    async def resolve_for_session(self, config_id: UUID | None) -> ModelConfig | None:
        """解析会话模型；无任何数据库配置时允许旧环境变量链路兜底。"""
        if config_id is not None:
            record = await self.require(config_id)
            if not record.is_enabled:
                raise AppError(
                    code="MODEL_CONFIG_DISABLED",
                    message="所选模型已停用，请选择其他模型",
                    status_code=409,
                )
            self._ensure_selectable(record)
            return record
        default = await self.session.scalar(
            select(ModelConfig).where(
                ModelConfig.is_default.is_(True),
                ModelConfig.is_enabled.is_(True),
                ModelConfig.execution_mode == "direct",
                ModelConfig.supports_streaming.is_(True),
            )
        )
        if default is not None:
            return default
        any_config = await self.session.scalar(select(ModelConfig.id).limit(1))
        if any_config is None:
            return None
        raise AppError(
            code="MODEL_DEFAULT_NOT_CONFIGURED",
            message="尚未配置可用的默认模型",
            status_code=503,
        )

    async def list(self, *, enabled_only: bool = False) -> ModelConfigListResponse:
        """列出模型配置。"""
        statement = select(ModelConfig).order_by(
            ModelConfig.is_default.desc(),
            ModelConfig.created_at.asc(),
        )
        if enabled_only:
            statement = statement.where(ModelConfig.is_enabled.is_(True))
        records = list((await self.session.scalars(statement)).all())
        return ModelConfigListResponse(items=[self._to_read(item) for item in records])

    async def list_available(self) -> AvailableModelListResponse:
        """返回不含供应商地址和凭据提示的启用模型目录。"""
        records = list(
            (
                await self.session.scalars(
                    select(ModelConfig)
                    .where(
                        ModelConfig.is_enabled.is_(True),
                        ModelConfig.execution_mode == "direct",
                        ModelConfig.supports_streaming.is_(True),
                    )
                    .order_by(ModelConfig.is_default.desc(), ModelConfig.created_at.asc())
                )
            ).all()
        )
        return AvailableModelListResponse(
            items=[
                AvailableModelRead(
                    id=item.id,
                    name=item.name,
                    model_id=item.model_id,
                    execution_mode=item.execution_mode,
                    is_default=item.is_default,
                    supports_streaming=item.supports_streaming,
                    supports_tools=item.supports_tools,
                    supports_thinking=item.supports_thinking,
                )
                for item in records
            ]
        )

    async def decrypt_api_key(self, record: ModelConfig) -> str:
        """为 Provider 解密 API Key；调用端不得记录返回值。"""
        return self.cipher.decrypt(record.api_key_ciphertext)

    @staticmethod
    def _ensure_selectable(record: ModelConfig) -> None:
        """防止手工入库或旧版配置绕过首版 Direct Chat 能力边界。"""
        if record.execution_mode != "direct":
            raise AppError(
                code="MODEL_EXECUTION_MODE_UNSUPPORTED",
                message="当前版本尚未启用 Agent/Harness 执行模式",
                status_code=409,
            )
        if not record.supports_streaming:
            raise AppError(
                code="MODEL_STREAMING_UNSUPPORTED",
                message="当前模型不支持手机端所需的流式输出",
                status_code=409,
            )

    async def _clear_default(self) -> None:
        """清理旧默认标记并先 flush，避免部分唯一索引冲突。"""
        await self.session.execute(
            update(ModelConfig).where(ModelConfig.is_default.is_(True)).values(is_default=False)
        )
        await self.session.flush()

    async def _commit_or_conflict(self) -> None:
        """将数据库唯一约束错误转为稳定 API 错误。"""
        try:
            await self.session.commit()
        except IntegrityError as error:
            await self.session.rollback()
            raise AppError(
                code="MODEL_CONFIG_CONFLICT",
                message="模型名称或服务地址与已有配置重复",
                status_code=409,
            ) from error

    @staticmethod
    def _to_read(record: ModelConfig) -> ModelConfigRead:
        """构造不含密钥密文的输出。"""
        return ModelConfigRead.model_validate(record)
