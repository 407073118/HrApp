"""运行配置安全测试。"""

import pytest

from app.core.config import Settings
from app.main import create_app


def test_blank_openai_key_is_treated_as_not_configured() -> None:
    """.env中的空OpenAI密钥应视为未配置，以便Chat在建流前返回503。"""
    settings = Settings(openai_api_key="")

    assert settings.openai_api_key is None


def test_production_rejects_placeholder_secret() -> None:
    """生产环境必须拒绝示例密钥，防止直接复制配置后上线。"""
    settings = Settings(
        environment="production",
        secret_key="replace-with-a-random-secret-at-least-32-characters",
        database_url="postgresql+asyncpg://user:password@database/herun",
        redis_url="redis://redis:6379/0",
    )

    with pytest.raises(ValueError, match="HERUN_SECRET_KEY"):
        settings.validate_runtime_safety()


def test_comma_separated_list_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Docker中使用逗号配置信任域名和CORS时应能正常解析。"""
    monkeypatch.setenv("HERUN_TRUSTED_HOSTS", "api.example.com,localhost")
    monkeypatch.setenv("HERUN_CORS_ORIGINS", "https://admin.example.com")

    settings = Settings(_env_file=None)

    assert settings.trusted_hosts == ["api.example.com", "localhost"]
    assert settings.cors_origins == ["https://admin.example.com"]


async def test_production_disables_public_api_documentation() -> None:
    """生产环境不应公开暴露内部API路由文档。"""
    settings = Settings(
        environment="production",
        secret_key="a-secure-production-secret-with-more-than-32-characters",
        database_url="postgresql+asyncpg://user:password@database/herun",
        redis_url="redis://redis:6379/0",
        trusted_hosts=["api.example.com"],
    )
    app = create_app(settings)

    assert app.docs_url is None
    assert app.redoc_url is None
    assert app.openapi_url is None
    await app.state.database.dispose()
    await app.state.redis.aclose()
