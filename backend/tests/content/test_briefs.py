"""盘前早报模块测试。"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.briefs.models import Brief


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
    assert first.json()["source_filename"] == "2026-08-19_A股盘前早会报告.html"
    assert first.json()["source_storage_key"].endswith(".html")
    assert first.json()["source_size_bytes"] == len(html)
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


async def test_admin_list_includes_drafts_and_supports_status_filter(
    content_client: AsyncClient,
) -> None:
    """后台列表必须能看到未发布稿件，并按状态筛选。"""
    create_draft = await content_client.post(
        "/api/v1/briefs",
        json={
            "title": "2026-08-20 盘前草稿",
            "brief_date": "2026-08-20",
            "summary": "等待补充盘中验证。",
            "payload": {
                "summary": "等待补充盘中验证。",
                "highlights": [],
                "sections": [{"name": "待补充", "items": ["补充盘中验证路径"]}],
            },
            "classification": "internal",
        },
    )
    imported = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A.html", _brief_html(conclusion="已发布版本"), "text/html")},
    )

    draft_listing = await content_client.get("/api/v1/admin/briefs?status=draft")

    assert create_draft.status_code == 201
    assert imported.status_code == 201
    assert draft_listing.status_code == 200
    assert draft_listing.json()["total"] == 1
    assert [item["status"] for item in draft_listing.json()["items"]] == ["draft"]
    assert draft_listing.json()["items"][0]["title"] == "2026-08-20 盘前草稿"
    assert "source_storage_key" in draft_listing.json()["items"][0]


async def test_admin_list_rejects_unknown_status_value(content_client: AsyncClient) -> None:
    """后台状态筛选必须使用强类型枚举，非法值直接返回 422。"""
    response = await content_client.get("/api/v1/admin/briefs?status=broken")

    assert response.status_code == 422


async def test_admin_list_supports_keyword_and_date_filters(
    content_client: AsyncClient,
) -> None:
    """后台列表要支持关键词和日期区间筛选，便于按日报追溯。"""
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_A股盘前早会报告.html",
                _brief_html(conclusion="半导体链继续跟踪"),
                "text/html",
            )
        },
    )
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-18_A股盘前早会报告.html",
                _brief_html(conclusion="消费修复验证"),
                "text/html",
            )
        },
    )

    filtered = await content_client.get(
        "/api/v1/admin/briefs",
        params={
            "query": "A股盘前早会报告",
            "date_from": "2026-08-19",
            "date_to": "2026-08-19",
            "status": "published",
        },
    )

    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["brief_date"] == "2026-08-19"
    assert filtered.json()["items"][0]["source_filename"] == "2026-08-19_A股盘前早会报告.html"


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


async def test_admin_list_supports_filters_and_pagination(
    content_client: AsyncClient,
) -> None:
    """管理列表应支持状态、关键词、日期区间与分页组合筛选。"""
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-18_A.html",
                _brief_html(conclusion="芯片链先看库存去化"),
                "text/html",
            )
        },
    )
    first_same_day = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_A.html",
                _brief_html(conclusion="算力链看资本开支验证"),
                "text/html",
            )
        },
    )
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_B.html",
                _brief_html(conclusion="消费电子关注补库节奏"),
                "text/html",
            )
        },
    )

    archived_id = first_same_day.json()["id"]
    query_response = await content_client.get(
        "/api/v1/admin/briefs",
        params={
            "status": "archived",
            "query": "2026-08-19_A.html",
            "date_from": "2026-08-19",
            "date_to": "2026-08-19",
            "page": 1,
            "page_size": 5,
        },
    )
    page_response = await content_client.get(
        "/api/v1/admin/briefs",
        params={"page": 1, "page_size": 2},
    )

    assert query_response.status_code == 200
    assert query_response.json()["total"] == 1
    assert [item["id"] for item in query_response.json()["items"]] == [archived_id]
    assert page_response.status_code == 200
    assert page_response.json()["total"] == 3
    assert [item["brief_date"] for item in page_response.json()["items"]] == [
        "2026-08-19",
        "2026-08-19",
    ]
    assert [item["version"] for item in page_response.json()["items"]] == [2, 1]
    second_page_response = await content_client.get(
        "/api/v1/admin/briefs",
        params={"page": 2, "page_size": 2},
    )
    assert second_page_response.status_code == 200
    assert [item["brief_date"] for item in second_page_response.json()["items"]] == ["2026-08-18"]


async def test_admin_list_keyword_matches_source_filename_only(
    content_client: AsyncClient,
) -> None:
    """后台关键词筛选只需命中标题、摘要、来源文件三项。"""
    await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_半导体晨会.html",
                _brief_html(conclusion="这个关键词不出现"),
                "text/html",
            )
        },
    )

    filtered = await content_client.get(
        "/api/v1/admin/briefs",
        params={"query": "半导体晨会"},
    )

    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["source_filename"] == "2026-08-19_半导体晨会.html"


async def test_admin_detail_reads_unpublished_brief(
    content_client: AsyncClient,
) -> None:
    """后台详情应允许查看草稿和审核中内容。"""
    create_draft = await content_client.post(
        "/api/v1/briefs",
        json={
            "title": "2026-08-20 盘前草稿",
            "brief_date": "2026-08-20",
            "summary": "等待补充盘中验证。",
            "payload": {
                "summary": "等待补充盘中验证。",
                "highlights": [],
                "sections": [{"name": "待补充", "items": ["补充盘中验证路径"]}],
            },
            "classification": "internal",
        },
    )
    brief_id = create_draft.json()["id"]

    detail = await content_client.get(f"/api/v1/admin/briefs/{brief_id}")

    assert detail.status_code == 200
    assert detail.json()["status"] == "draft"
    assert detail.json()["id"] == brief_id
    assert "source_storage_key" in detail.json()


async def test_admin_detail_preserves_404_semantics_for_insufficient_clearance(
    content_app: tuple[FastAPI, Any],
) -> None:
    """后台详情仍需遵守密级过滤，不足密级时继续返回 404。"""
    app, _ = content_app
    elevated_client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    try:
        restricted_create = await elevated_client.post(
            "/api/v1/briefs",
            json={
                "title": "2026-08-20 核心日报",
                "brief_date": "2026-08-20",
                "summary": "仅核心成员可见。",
                "payload": {
                    "summary": "仅核心成员可见。",
                    "highlights": ["核心持仓变化"],
                    "sections": [{"name": "核心", "items": ["核心数据"]}],
                },
                "classification": "restricted",
            },
        )
        brief_id = restricted_create.json()["id"]

        app.dependency_overrides[get_current_principal] = lambda: AuthenticatedPrincipal(
            user_id=uuid4(),
            username="limited-user",
            is_active=True,
            clearance_level=10,
            roles=["researcher"],
            permissions={"brief:read", "brief:publish"},
        )

        limited_client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        try:
            detail = await limited_client.get(f"/api/v1/admin/briefs/{brief_id}")
        finally:
            await limited_client.aclose()
    finally:
        await elevated_client.aclose()

    assert detail.status_code == 404
    assert detail.json()["error"]["code"] == "BRIEF_NOT_FOUND"


async def test_admin_endpoints_require_publish_permission_even_for_read_only_viewer(
    content_app: tuple[FastAPI, Any],
) -> None:
    """后台 list/detail/source 只允许具备 publish 权限的管理角色访问。"""
    app, _ = content_app
    admin_client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    try:
        imported = await admin_client.post(
            "/api/v1/admin/briefs/import",
            files={"file": ("2026-08-19_A.html", _brief_html(conclusion="权限边界"), "text/html")},
        )
        brief_id = imported.json()["id"]

        app.dependency_overrides[get_current_principal] = lambda: AuthenticatedPrincipal(
            user_id=uuid4(),
            username="viewer-only",
            is_active=True,
            clearance_level=30,
            roles=["researcher"],
            permissions={"brief:read"},
        )
        readonly_client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        try:
            list_response = await readonly_client.get("/api/v1/admin/briefs")
            detail_response = await readonly_client.get(f"/api/v1/admin/briefs/{brief_id}")
            source_response = await readonly_client.get(f"/api/v1/admin/briefs/{brief_id}/source")
        finally:
            await readonly_client.aclose()
    finally:
        await admin_client.aclose()

    assert list_response.status_code == 403
    assert detail_response.status_code == 403
    assert source_response.status_code == 403


async def test_admin_import_persists_source_file_and_supports_download(
    content_client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    """导入后的原始 HTML 必须落盘，并允许后台按记录下载。"""
    html = _brief_html(conclusion="下载原文检查时间线")
    import_response = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_source.html", html, "text/html")},
    )
    brief_id = import_response.json()["id"]

    async with db_session_factory() as session:
        record = await session.get(Brief, UUID(brief_id))

    assert record is not None
    assert record.source_filename == "2026-08-19_source.html"
    assert record.source_storage_key is not None
    assert record.source_size_bytes == len(html)
    stored_path = tmp_path / "storage" / record.source_storage_key
    assert stored_path.read_bytes() == html

    download_response = await content_client.get(f"/api/v1/admin/briefs/{brief_id}/source")

    assert download_response.status_code == 200
    assert download_response.headers["content-type"].startswith("text/html")
    assert "attachment;" in download_response.headers["content-disposition"]
    assert download_response.content == html


async def test_public_brief_responses_do_not_expose_source_storage_metadata(
    content_client: AsyncClient,
) -> None:
    """公共列表和公共详情不应暴露后台原始文件元数据。"""
    imported = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={"file": ("2026-08-19_A.html", _brief_html(conclusion="公共接口脱敏"), "text/html")},
    )
    brief_id = imported.json()["id"]

    listing = await content_client.get("/api/v1/briefs")
    detail = await content_client.get(f"/api/v1/briefs/{brief_id}")

    assert listing.status_code == 200
    assert detail.status_code == 200
    for payload in [listing.json()["items"][0], detail.json()]:
        assert "source_sha256" not in payload
        assert "source_filename" not in payload
        assert "source_storage_key" not in payload
        assert "source_size_bytes" not in payload


async def test_admin_source_download_rejects_path_traversal(
    content_client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """即使数据库被污染成恶意路径，下载接口也必须拒绝访问。"""
    import_response = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_source.html",
                _brief_html(conclusion="安全校验"),
                "text/html",
            )
        },
    )
    brief_id = import_response.json()["id"]

    async with db_session_factory() as session:
        record = await session.get(Brief, UUID(brief_id))
        assert record is not None
        record.source_storage_key = "../../etc/passwd"
        await session.commit()

    download_response = await content_client.get(f"/api/v1/admin/briefs/{brief_id}/source")

    assert download_response.status_code == 400
    assert download_response.json()["error"]["code"] == "BRIEF_SOURCE_PATH_INVALID"


async def test_admin_source_download_reports_missing_file(
    content_client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    """磁盘文件缺失时应返回清晰错误，而不是泄露服务器异常。"""
    import_response = await content_client.post(
        "/api/v1/admin/briefs/import",
        files={
            "file": (
                "2026-08-19_source.html",
                _brief_html(conclusion="缺文件场景"),
                "text/html",
            )
        },
    )
    brief_id = import_response.json()["id"]

    async with db_session_factory() as session:
        record = await session.get(Brief, UUID(brief_id))
        assert record is not None
        stored_path = tmp_path / "storage" / str(record.source_storage_key)

    stored_path.unlink()
    download_response = await content_client.get(f"/api/v1/admin/briefs/{brief_id}/source")

    assert download_response.status_code == 404
    assert download_response.json()["error"]["code"] == "BRIEF_SOURCE_FILE_MISSING"
