"""模型配置服务测试。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError


async def test_model_api_key_is_encrypted_and_response_is_masked(
    model_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """模型密钥必须加密落库，并且读取接口只能返回脱敏提示。"""
    from app.modules.models.credentials import ModelCredentialCipher
    from app.modules.models.models import ModelConfig
    from app.modules.models.schemas import ModelConfigCreate
    from app.modules.models.service import ModelConfigService

    service = ModelConfigService(
        model_session,
        cipher=ModelCredentialCipher(test_settings),
    )
    created = await service.create(
        ModelConfigCreate(
            name="DeepSeek 快速问答",
            provider_type="openai_compatible",
            base_url="https://api.deepseek.com",
            model_id="deepseek-v4-flash",
            api_key="sk-test-secret-1234567890",
            is_enabled=True,
            is_default=True,
            supports_streaming=True,
            supports_tools=True,
            supports_thinking=False,
        )
    )
    record = await model_session.scalar(select(ModelConfig).where(ModelConfig.id == created.id))

    assert record is not None
    assert "sk-test-secret" not in record.api_key_ciphertext
    assert created.has_api_key is True
    assert created.api_key_hint == "sk-t...7890"
    assert not hasattr(created, "api_key")
    assert await service.decrypt_api_key(record) == "sk-test-secret-1234567890"


async def test_new_default_model_replaces_previous_default(
    model_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """系统只允许一个默认模型，新默认值应原子替换旧默认值。"""
    from app.modules.models.credentials import ModelCredentialCipher
    from app.modules.models.models import ModelConfig
    from app.modules.models.schemas import ModelConfigCreate
    from app.modules.models.service import ModelConfigService

    service = ModelConfigService(model_session, cipher=ModelCredentialCipher(test_settings))
    first = await service.create(
        ModelConfigCreate(
            name="模型 A",
            provider_type="openai_compatible",
            base_url="https://api-a.example.com",
            model_id="model-a",
            api_key="sk-model-a-12345678",
            is_default=True,
        )
    )
    second = await service.create(
        ModelConfigCreate(
            name="模型 B",
            provider_type="openai_compatible",
            base_url="https://api-b.example.com",
            model_id="model-b",
            api_key="sk-model-b-12345678",
            is_default=True,
        )
    )
    records = list((await model_session.scalars(select(ModelConfig))).all())

    assert first.id != second.id
    assert [item.name for item in records if item.is_default] == ["模型 B"]


async def test_default_model_cannot_be_disabled_without_replacement(
    model_session: AsyncSession,
    test_settings: Settings,
) -> None:
    """唯一默认模型不能直接停用，避免 Chat 在运行期失去 Provider。"""
    from app.modules.models.credentials import ModelCredentialCipher
    from app.modules.models.schemas import ModelConfigCreate, ModelConfigUpdate
    from app.modules.models.service import ModelConfigService

    service = ModelConfigService(model_session, cipher=ModelCredentialCipher(test_settings))
    created = await service.create(
        ModelConfigCreate(
            name="默认模型",
            provider_type="openai_compatible",
            base_url="https://api.example.com",
            model_id="default-model",
            api_key="sk-default-model-12345678",
            is_default=True,
        )
    )

    try:
        await service.update(created.id, ModelConfigUpdate(is_enabled=False))
    except AppError as error:
        assert error.code == "MODEL_DEFAULT_DISABLE_FORBIDDEN"
    else:  # pragma: no cover - 失败时给出明确原因
        raise AssertionError("停用默认模型应被拒绝")
