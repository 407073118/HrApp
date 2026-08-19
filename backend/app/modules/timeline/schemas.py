"""时间线接口与服务层Schema。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator

TimelineTargetType = Literal["brief", "report", "document", "external"]


class TimelineEventCreate(BaseModel):
    """创建时间线事件时需要的字段。"""

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1)
    event_date: date
    starts_at: datetime
    ends_at: datetime
    source: str = Field(min_length=1, max_length=120)
    is_published: bool = False
    target_type: TimelineTargetType | None = None
    target_id: str | None = Field(default=None, min_length=1, max_length=64)
    target_url: AnyHttpUrl | None = None

    @model_validator(mode="after")
    def validate_time_range(self) -> TimelineEventCreate:
        """开始时间必须早于结束时间。"""
        if self.ends_at <= self.starts_at:
            raise ValueError("结束时间必须晚于开始时间")
        if self.target_type in {"brief", "report", "document"}:
            if self.target_id is None or self.target_url is not None:
                raise ValueError("内部跳转必须仅提供target_id")
        elif self.target_type == "external":
            if self.target_url is None or self.target_id is not None:
                raise ValueError("外部跳转必须仅提供target_url")
        elif self.target_id is not None or self.target_url is not None:
            raise ValueError("提供跳转目标时必须同时提供target_type")
        return self


class TimelineEventRead(BaseModel):
    """返回给调用方的时间线事件结构。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str
    event_date: date
    starts_at: datetime
    ends_at: datetime
    source: str
    is_published: bool
    runtime_status: Literal["upcoming", "ongoing", "completed"]
    target_type: TimelineTargetType | None
    target_id: str | None
    target_url: str | None
