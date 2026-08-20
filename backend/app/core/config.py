"""集中管理应用配置。

所有生产差异都通过环境变量表达，禁止在业务模块中直接读取环境变量，
这样既便于测试覆盖，也能避免配置散落导致的安全问题。
"""

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """合润后端的强类型运行配置。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="HERUN_",
        case_sensitive=False,
        extra="ignore",
        # 列表环境变量由下方校验器同时支持JSON与逗号格式。
        enable_decoding=False,
    )

    app_name: str = "合润移动投研后端"
    environment: Literal["local", "test", "staging", "production"] = "local"
    debug: bool = False
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite+aiosqlite:///./herun.db"
    database_echo: bool = False
    database_pool_size: int = Field(default=10, ge=1, le=100)
    database_max_overflow: int = Field(default=20, ge=0, le=200)
    database_pool_timeout_seconds: int = Field(default=30, ge=1, le=300)
    database_pool_recycle_seconds: int = Field(default=1_800, ge=60, le=86_400)
    secret_key: SecretStr = SecretStr("local-only-change-me-at-least-32-characters")
    model_credential_key: SecretStr | None = None
    access_token_minutes: int = Field(default=15, ge=5, le=120)
    refresh_token_days: int = Field(default=14, ge=1, le=90)
    jwt_issuer: str = Field(default="herun-backend", min_length=3, max_length=128)
    jwt_audience: str = Field(default="herun-mobile", min_length=3, max_length=128)
    cors_origins: list[str] = Field(default_factory=list)
    trusted_hosts: list[str] = Field(default_factory=lambda: ["localhost", "127.0.0.1", "test"])
    redis_url: str | None = None
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-5.6-luna"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_store_responses: bool = False
    # 默认只允许内部级文档进入外部模型，高密级需合规明确放开。
    openai_max_document_classification: int = Field(default=2, ge=1, le=4)
    storage_path: str = "./storage"
    max_upload_bytes: int = Field(
        default=25 * 1024 * 1024,
        ge=1024,
        le=100 * 1024 * 1024,
    )
    rate_limit_per_minute: int = Field(default=60, ge=1, le=10_000)
    login_rate_limit_per_minute: int = Field(default=10, ge=1, le=1_000)
    chat_rate_limit_per_minute: int = Field(default=20, ge=1, le=1_000)

    @field_validator("cors_origins", "trusted_hosts", mode="before")
    @classmethod
    def parse_comma_separated_values(cls, value: object) -> object:
        """允许环境变量使用逗号分隔，同时保留JSON数组配置能力。"""
        if isinstance(value, str):
            normalized = value.strip()
            if normalized.startswith("["):
                parsed = json.loads(normalized)
                if not isinstance(parsed, list):
                    raise ValueError("域名配置必须是JSON数组或逗号分隔字符串")
                return parsed
            return [item.strip() for item in normalized.split(",") if item.strip()]
        return value

    @field_validator("secret_key")
    @classmethod
    def validate_production_secret(cls, value: SecretStr, info: object) -> SecretStr:
        """生产密钥的最终校验在应用启动时执行，此处确保基础长度。"""
        if len(value.get_secret_value()) < 32:
            raise ValueError("HERUN_SECRET_KEY长度不得少于32个字符")
        return value

    @field_validator("model_credential_key", "openai_api_key", mode="before")
    @classmethod
    def normalize_optional_secret(cls, value: object) -> object:
        """将空字符串密钥视为未配置，避免误把空值当成有效凭据。"""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    def validate_runtime_safety(self) -> None:
        """在生产启动前阻止危险的默认配置。"""
        if self.environment == "production":
            if self.debug:
                raise ValueError("生产环境禁止开启debug")
            secret = self.secret_key.get_secret_value().casefold()
            if any(marker in secret for marker in ("local-only", "replace-", "change-me")):
                raise ValueError("生产环境必须设置独立的HERUN_SECRET_KEY")
            if self.database_url.startswith("sqlite"):
                raise ValueError("生产环境必须使用PostgreSQL数据库")
            if not self.redis_url:
                raise ValueError("生产环境必须配置Redis以实现分布式限流")
            if self.openai_store_responses:
                raise ValueError("私募生产环境必须设置HERUN_OPENAI_STORE_RESPONSES=false")
            if "*" in self.trusted_hosts or "*" in self.cors_origins:
                raise ValueError("生产环境禁止使用通配信任域名或CORS源")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """返回进程级配置单例，测试可通过清理缓存重新加载。"""
    settings = Settings()
    settings.validate_runtime_safety()
    return settings
