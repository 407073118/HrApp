"""移动首页聚合Schema。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

UnreadCountSemantics = Literal["tracked"]


class HomeModuleBadge(BaseModel):
    """首页模块角标。

    `unread_count` 基于用户已读回执实时统计，客户端可直接渲染角标。
    """

    total_count: int
    unread_count: int
    unread_count_semantics: UnreadCountSemantics


class HomeModuleBadges(BaseModel):
    """首页各模块角标集合。"""

    briefs: HomeModuleBadge
    timeline: HomeModuleBadge
    reports: HomeModuleBadge


class HomeBriefSummary(BaseModel):
    """首页今日摘要卡片。"""

    id: UUID
    title: str
    brief_date: date
    summary: str
    highlights: list[str]
    classification: Literal["internal", "core", "restricted"]
    published_at: datetime | None


class HomeTimelineItem(BaseModel):
    """首页时间线条目。"""

    id: UUID
    title: str
    description: str
    event_date: date
    starts_at: datetime
    ends_at: datetime
    source: str
    is_published: bool
    runtime_status: Literal["upcoming", "ongoing", "completed"]
    target_type: Literal["brief", "report", "document", "external"] | None
    target_id: str | None
    target_url: str | None


class HomeTimelineSection(BaseModel):
    """首页时间线区域。"""

    items: list[HomeTimelineItem]
    total_count: int
    max_items: int


class HomeReportCard(BaseModel):
    """首页重点/最新研报卡片。"""

    id: UUID
    title: str
    summary: str
    tags: list[str]
    classification: Literal["internal", "core", "restricted"]
    published_at: datetime | None


class HomeReportSection(BaseModel):
    """首页重点研报区域。"""

    items: list[HomeReportCard]
    total_count: int
    max_items: int


class HomeFeedRead(BaseModel):
    """首页一次请求即可渲染的聚合响应。"""

    trade_date: date
    summary_brief: HomeBriefSummary | None
    timeline: HomeTimelineSection
    reports: HomeReportSection
    module_badges: HomeModuleBadges
