"""研报Schema。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClassificationName = Literal["internal", "core", "restricted"]
ReportStatus = Literal["draft", "published"]


class ReportCreate(BaseModel):
    """创建研报的输入。"""

    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1)
    body: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    classification: ClassificationName = "internal"
    author_id: str = Field(min_length=1, max_length=64)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        """清理空标签，避免搜索噪声。"""
        return [tag.strip() for tag in tags if tag.strip()]


class ReportCreateRequest(BaseModel):
    """客户端创建研报请求，作者身份由服务端绑定。"""

    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1)
    body: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    classification: ClassificationName = "internal"

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str]) -> list[str]:
        """清理客户端传入的空标签。"""
        return [tag.strip() for tag in tags if tag.strip()]

    def to_command(self, *, author_id: str) -> ReportCreate:
        """生成携带真实登录用户的内部创建命令。"""
        return ReportCreate(**self.model_dump(), author_id=author_id)


class ReportUpdate(BaseModel):
    """更新研报的输入。"""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, min_length=1)
    body: str | None = Field(default=None, min_length=1)
    tags: list[str] | None = None
    classification: ClassificationName | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, tags: list[str] | None) -> list[str] | None:
        """更新时也统一清理空标签。"""
        if tags is None:
            return None
        return [tag.strip() for tag in tags if tag.strip()]


class ReportRead(BaseModel):
    """返回给客户端的研报结构。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    summary: str
    body: str
    tags: list[str]
    classification: ClassificationName
    classification_level: int
    status: ReportStatus
    author_id: str
    publisher_id: str | None
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ReportPublishRequest(BaseModel):
    """发布研报请求。"""

    # 发布人从JWT主体获取，不接受客户端自报身份。


class ReportListResponse(BaseModel):
    """研报分页列表。"""

    items: list[ReportRead]
    total: int
    page: int
    page_size: int
