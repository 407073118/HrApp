"""盘前早报模块测试。"""

from __future__ import annotations

from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.errors import AppError


async def test_brief_state_flow_requires_review_before_publish_and_allows_archive(
    db_session: object,
) -> None:
    """早报必须先送审再发布，非法状态流应被拒绝，发布后允许归档。"""
    brief_service_cls = __import__(
        "app.modules.briefs.services", fromlist=["BriefService"]
    ).BriefService
    brief_create_cls = __import__(
        "app.modules.briefs.schemas", fromlist=["BriefCreate"]
    ).BriefCreate
    brief_update_cls = __import__(
        "app.modules.briefs.schemas", fromlist=["BriefUpdate"]
    ).BriefUpdate

    service = brief_service_cls(db_session)
    author_id = str(uuid4())
    created = await service.create_brief(
        brief_create_cls(
            title="2026-08-19 盘前早报",
            brief_date=date(2026, 8, 19),
            summary="概览隔夜市场与今日重点。",
            payload={
                "summary": "美股震荡，关注半导体链。",
                "highlights": ["英伟达链景气延续"],
                "sections": [
                    {
                        "name": "宏观",
                        "items": ["美债收益率回落", "美元指数震荡"],
                    }
                ],
            },
            classification="core",
            author_id=author_id,
        )
    )

    with pytest.raises(AppError) as direct_publish_error:
        await service.publish_brief(created.id, publisher_id=str(uuid4()))
    assert direct_publish_error.value.code == "BRIEF_STATUS_TRANSITION_INVALID"

    with pytest.raises(AppError) as cross_author_edit_error:
        await service.update_brief(
            created.id,
            brief_update_cls(summary="尝试篡改他人早报"),
            actor_id=str(uuid4()),
        )
    assert cross_author_edit_error.value.code == "BRIEF_EDIT_FORBIDDEN"

    reviewing = await service.submit_for_review(
        created.id,
        reviewer_id=str(uuid4()),
        review_notes="请重点复核行业数据",
    )
    assert reviewing.status == "reviewing"
    assert reviewing.review_notes == "请重点复核行业数据"

    revised = await service.update_brief(
        created.id,
        brief_update_cls(
            summary="补充隔夜市场与行业催化。",
            payload={
                "summary": "市场等待联储纪要。",
                "highlights": ["国产算力链跟踪"],
                "sections": [
                    {
                        "name": "行业",
                        "items": ["半导体设备交期改善", "云厂商资本开支继续上修"],
                    }
                ],
            },
        ),
        actor_id=author_id,
    )
    assert revised.version == 2

    published = await service.publish_brief(created.id, publisher_id=str(uuid4()))
    assert published.status == "published"
    assert published.published_at is not None

    archived = await service.archive_brief(
        created.id,
        archived_by=str(uuid4()),
        reason="当日版本归档",
    )
    assert archived.status == "archived"

    with pytest.raises(AppError) as archived_submit_error:
        await service.submit_for_review(created.id, reviewer_id=str(uuid4()))
    assert archived_submit_error.value.code == "BRIEF_STATUS_TRANSITION_INVALID"


async def test_brief_router_returns_404_for_unknown_resource(
    content_client: AsyncClient,
) -> None:
    """查询不存在的早报详情时，应返回404。"""
    response = await content_client.get(f"/api/v1/briefs/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "BRIEF_NOT_FOUND"
