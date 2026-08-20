"""模型配置 API Schema。"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field

ProviderType = Literal["openai_compatible"]
ExecutionMode = Literal["direct", "agent"]
WritableExecutionMode = Literal["direct"]


class ModelConfigCreate(BaseModel):
    """创建模型配置的管理员输入。"""

    name: str = Field(min_length=1, max_length=100)
    provider_type: ProviderType = "openai_compatible"
    base_url: AnyHttpUrl
    model_id: str = Field(min_length=1, max_length=255)
    api_key: str = Field(min_length=8, max_length=2048)
    # Agent/Harness 执行器尚未上线，首版管理 API 只允许直接问答。
    execution_mode: WritableExecutionMode = "direct"
    is_enabled: bool = True
    is_default: bool = False
    supports_streaming: bool = True
    supports_tools: bool = False
    supports_thinking: bool = False
    max_document_classification: int = Field(default=2, ge=1, le=4)


class ModelConfigUpdate(BaseModel):
    """更新模型配置；未提供的字段保持不变。"""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    base_url: AnyHttpUrl | None = None
    model_id: str | None = Field(default=None, min_length=1, max_length=255)
    api_key: str | None = Field(default=None, min_length=8, max_length=2048)
    execution_mode: WritableExecutionMode | None = None
    is_enabled: bool | None = None
    is_default: bool | None = None
    supports_streaming: bool | None = None
    supports_tools: bool | None = None
    supports_thinking: bool | None = None
    max_document_classification: int | None = Field(default=None, ge=1, le=4)


class ModelConfigRead(BaseModel):
    """脱敏后的模型配置。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    provider_type: ProviderType
    base_url: str
    model_id: str
    execution_mode: ExecutionMode
    is_enabled: bool
    is_default: bool
    supports_streaming: bool
    supports_tools: bool
    supports_thinking: bool
    max_document_classification: int
    has_api_key: bool = True
    api_key_hint: str


class ModelConfigListResponse(BaseModel):
    """模型配置列表。"""

    items: list[ModelConfigRead]


class AvailableModelRead(BaseModel):
    """手机端可安全展示的模型能力。"""

    id: UUID
    name: str
    model_id: str
    execution_mode: ExecutionMode
    is_default: bool
    supports_streaming: bool
    supports_tools: bool
    supports_thinking: bool


class AvailableModelListResponse(BaseModel):
    """当前用户可选择的启用模型。"""

    items: list[AvailableModelRead]
