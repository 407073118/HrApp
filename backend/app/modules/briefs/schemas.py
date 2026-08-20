"""盘前早报Schema。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClassificationName = Literal["internal", "core", "restricted"]
BriefStatus = Literal["draft", "reviewing", "published", "archived"]


class BriefPayloadSection(BaseModel):
    """单个内容分区。"""

    name: str = Field(min_length=1, max_length=80)
    items: list[str] = Field(min_length=1)

    @field_validator("items")
    @classmethod
    def validate_items(cls, items: list[str]) -> list[str]:
        """每个区块至少要有一个非空条目。"""
        normalized = [item.strip() for item in items if item.strip()]
        if not normalized:
            raise ValueError("每个区块至少需要一个有效条目")
        return normalized


class BriefPayloadSource(BaseModel):
    """本地生成日报的来源信息，便于去重和追溯。"""

    filename: str = Field(min_length=1, max_length=255)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class BriefPayload(BaseModel):
    """结构化早报正文。"""

    summary: str = Field(min_length=1)
    highlights: list[str] = Field(default_factory=list)
    sections: list[BriefPayloadSection] = Field(min_length=1)
    source: BriefPayloadSource | None = None


class BriefCreate(BaseModel):
    """创建早报的输入。"""

    title: str = Field(min_length=1, max_length=200)
    brief_date: date
    summary: str = Field(min_length=1)
    payload: BriefPayload
    classification: ClassificationName = "internal"
    author_id: str = Field(min_length=1, max_length=64)
    source_filename: str | None = Field(default=None, min_length=1, max_length=255)
    source_storage_key: str | None = Field(default=None, min_length=1, max_length=512)
    source_size_bytes: int | None = Field(default=None, ge=1)


class BriefCreateRequest(BaseModel):
    """客户端创建早报的请求，作者从已鉴权身份获取。"""

    title: str = Field(min_length=1, max_length=200)
    brief_date: date
    summary: str = Field(min_length=1)
    payload: BriefPayload
    classification: ClassificationName = "internal"

    def to_command(self, *, author_id: str) -> BriefCreate:
        """绑定服务端认证用户，防止客户端伪造作者。"""
        return BriefCreate(**self.model_dump(), author_id=author_id)


class BriefUpdate(BaseModel):
    """更新早报内容的输入。"""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = Field(default=None, min_length=1)
    payload: BriefPayload | None = None
    classification: ClassificationName | None = None


class BriefRead(BaseModel):
    """返回给公共客户端的早报对象。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    brief_date: date
    summary: str
    payload: BriefPayload
    classification: ClassificationName
    classification_level: int
    status: BriefStatus
    version: int
    author_id: str
    reviewer_id: str | None
    publisher_id: str | None
    archived_by: str | None
    review_requested_at: datetime | None
    published_at: datetime | None
    archived_at: datetime | None
    review_notes: str | None
    archive_reason: str | None
    created_at: datetime
    updated_at: datetime


class AdminBriefRead(BriefRead):
    """返回给管理后台的早报对象，包含原始文件追溯字段。"""

    source_sha256: str | None = None
    source_filename: str | None = None
    source_storage_key: str | None = None
    source_size_bytes: int | None = None


class BriefReviewRequest(BaseModel):
    """提交审核请求。"""

    reviewer_id: UUID
    review_notes: str | None = None


class BriefReturnToDraftRequest(BaseModel):
    """退回草稿请求。"""

    review_notes: str = Field(min_length=1)


class BriefPublishRequest(BaseModel):
    """发布请求。"""

    # 发布人只从JWT主体获取，请求体留作后续审批字段扩展。


class BriefArchiveRequest(BaseModel):
    """归档请求。"""

    reason: str = Field(min_length=1)


class BriefListResponse(BaseModel):
    """早报列表。"""

    items: list[BriefRead]
    total: int
    page: int
    page_size: int


class AdminBriefListResponse(BaseModel):
    """管理后台早报列表。"""

    items: list[AdminBriefRead]
    total: int
    page: int
    page_size: int
