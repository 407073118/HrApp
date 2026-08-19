"""盘前早报模块测试。"""

from __future__ import annotations

import asyncio
from datetime import date
from uuid import uuid4

import pytest
from httpx import AsyncClient, Response

from app.core.errors import AppError


def _brief_html(*, conclusion: str) -> bytes:
    """构造接近本地生成器产物的最小 HTML 日报。"""
    return f"""
    <html><head>
      <meta charset="utf-8">
      <meta name="description" content="今日先看组合影响，再看盘中验证。">
      <title>2026-08-19 A股盘前早会报告</title>
    </head><body>
      <h1>A股盘前早会报告</h1>
      <h2>30秒摘要</h2><ul><li>{conclusion}</li></ul>
      <h2>今日验证</h2><p>09:40 检查科技广度与成交。</p>
    </body></html>
    """.encode()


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


async def test_admin_import_publishes_immediately_and_is_idempotent(
    content_client: AsyncClient,
) -> None:
    """管理后台上传 HTML 后应直接发布，相同文件重传不得产生重复日报。"""
    html = _brief_html(conclusion="指数稳定不等于赚钱效应修复")

    first = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A股盘前早会报告.html", html, "text/html")},
    )
    repeated = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A股盘前早会报告.html", html, "text/html")},
    )

    assert first.status_code == 201
    assert first.json()["status"] == "published"
    assert first.json()["version"] == 1
    assert first.json()["reviewer_id"] is None
    assert first.json()["published_at"] is not None
    assert first.json()["payload"]["source"]["filename"] == "2026-08-19_A股盘前早会报告.html"
    assert repeated.status_code == 200
    assert repeated.json()["id"] == first.json()["id"]


async def test_admin_import_archives_previous_same_day_version(
    content_client: AsyncClient,
) -> None:
    """同一日期上传新内容时，应自动归档旧版并发布递增版本。"""
    first = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_A股盘前早会报告.html",
                _brief_html(conclusion="第一版判断"),
                "text/html",
            )
        },
    )
    second = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_A股盘前早会报告.html",
                _brief_html(conclusion="第二版判断"),
                "text/html",
            )
        },
    )
    listing = await content_client.get("/api/v1/briefs")

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["version"] == 2
    assert second.json()["payload"]["highlights"][0] == "第二版判断"
    assert listing.status_code == 200
    assert [item["status"] for item in listing.json()["items"]] == ["published", "archived"]


async def test_admin_import_rejects_non_html_file(content_client: AsyncClient) -> None:
    """上传端点只接受 HTML，避免把任意文件当日报解析。"""
    response = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19.txt", b"not html", "text/plain")},
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "BRIEF_IMPORT_FILE_TYPE_INVALID"


async def test_admin_import_rejects_replay_of_archived_source(
    content_client: AsyncClient,
) -> None:
    """A→B 后再次上传旧 A 必须拒绝，不能把过期判断重新发布。"""
    first_html = _brief_html(conclusion="第一版判断")
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A.html", first_html, "text/html")},
    )
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_B.html",
                _brief_html(conclusion="第二版判断"),
                "text/html",
            )
        },
    )

    replay = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A.html", first_html, "text/html")},
    )

    assert replay.status_code == 409
    assert replay.json()["error"]["code"] == "BRIEF_IMPORT_STALE_REPLAY"


async def test_concurrent_same_day_imports_leave_one_published_version(
    content_client: AsyncClient,
) -> None:
    """并发直发必须串行化成唯一版本流，不能留下两个已发布版本。"""

    async def upload(filename: str, conclusion: str) -> Response:
        return await content_client.post(
            "/api/v1/admin/briefs/import",
            files={
                "file": (
                    filename,
                    _brief_html(conclusion=conclusion),
                    "text/html",
                )
            },
        )

    responses = await asyncio.gather(
        upload("2026-08-19_A.html", "并发版本 A"),
        upload("2026-08-19_B.html", "并发版本 B"),
    )
    listing = await content_client.get("/api/v1/briefs")

    assert [response.status_code for response in responses] == [201, 201]
    assert listing.status_code == 200
    items = listing.json()["items"]
    assert [item["version"] for item in items] == [2, 1]
    assert [item["status"] for item in items] == ["published", "archived"]
