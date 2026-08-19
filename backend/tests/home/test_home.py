"""首页聚合模块测试。"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from httpx import AsyncClient


async def test_home_feed_aggregates_visible_content_with_stable_order_and_caps(
    db_session: object,
) -> None:
    """首页应聚合可见内容，按稳定顺序输出，并遵守固定上限。"""
    brief_service_cls = __import__(
        "app.modules.briefs.services", fromlist=["BriefService"]
    ).BriefService
    brief_create_cls = __import__(
        "app.modules.briefs.schemas", fromlist=["BriefCreate"]
    ).BriefCreate
    report_service_cls = __import__(
        "app.modules.reports.services", fromlist=["ReportService"]
    ).ReportService
    report_create_cls = __import__(
        "app.modules.reports.schemas", fromlist=["ReportCreate"]
    ).ReportCreate
    timeline_service_cls = __import__(
        "app.modules.timeline.services", fromlist=["TimelineService"]
    ).TimelineService
    event_create_cls = __import__(
        "app.modules.timeline.schemas", fromlist=["TimelineEventCreate"]
    ).TimelineEventCreate
    home_service_cls = __import__("app.modules.home.services", fromlist=["HomeService"]).HomeService

    brief_service = brief_service_cls(db_session)
    report_service = report_service_cls(db_session)
    timeline_service = timeline_service_cls(db_session)
    home_service = home_service_cls(db_session)
    trade_date = date(2026, 8, 19)
    now = datetime(2026, 8, 19, 9, 30, tzinfo=UTC)
    home_user_id = uuid4()

    first_brief = await brief_service.create_brief(
        brief_create_cls(
            title="早报草稿",
            brief_date=trade_date,
            summary="较早版本。",
            payload={
                "summary": "旧版本概览。",
                "highlights": ["旧要点"],
                "sections": [{"name": "宏观", "items": ["旧内容"]}],
            },
            classification="internal",
            author_id=str(uuid4()),
        )
    )
    await brief_service.submit_for_review(first_brief.id, reviewer_id=str(uuid4()))
    await brief_service.publish_brief(first_brief.id, publisher_id=str(uuid4()))

    latest_brief = await brief_service.create_brief(
        brief_create_cls(
            title="今日盘前早报",
            brief_date=trade_date,
            summary="最新对外版本。",
            payload={
                "summary": "最新概览。",
                "highlights": ["重点行业跟踪"],
                "sections": [{"name": "行业", "items": ["半导体与算力链"]}],
            },
            classification="internal",
            author_id=str(uuid4()),
        )
    )
    await brief_service.submit_for_review(latest_brief.id, reviewer_id=str(uuid4()))
    await brief_service.publish_brief(latest_brief.id, publisher_id=str(uuid4()))

    for index in range(14):
        await timeline_service.create_event(
            event_create_cls(
                title=f"事件-{index:02d}",
                description="首页展示事件",
                event_date=trade_date,
                starts_at=now + timedelta(minutes=index),
                ends_at=now + timedelta(minutes=index + 30),
                source="Desk",
                is_published=index != 13,
            )
        )

    report_ids: list[str] = []
    for index, classification in enumerate(
        ["internal", "restricted", "core", "internal", "restricted", "core", "internal"]
    ):
        report = await report_service.create_report(
            report_create_cls(
                title=f"研报-{index:02d}",
                summary=f"摘要-{index}",
                body=f"正文-{index}",
                tags=["首页", f"tag-{index}"],
                classification=classification,
                author_id=str(uuid4()),
            )
        )
        await report_service.publish_report(report.id, publisher_id=str(uuid4()))
        report_ids.append(str(report.id))

    restricted_draft = await report_service.create_report(
        report_create_cls(
            title="未发布受限研报",
            summary="草稿不应返回",
            body="草稿",
            tags=["draft"],
            classification="restricted",
            author_id=str(uuid4()),
        )
    )

    home = await home_service.get_home_feed(
        trade_date=trade_date,
        viewer_level=20,
        user_id=home_user_id,
        now=now,
    )

    assert home.trade_date == trade_date
    assert home.summary_brief is not None
    assert home.summary_brief.title == "今日盘前早报"
    assert home.module_badges.briefs.total_count == 2
    assert home.module_badges.briefs.unread_count == 2
    assert home.module_badges.briefs.unread_count_semantics == "tracked"

    assert len(home.timeline.items) == 12
    assert home.timeline.total_count == 13
    assert home.module_badges.timeline.unread_count == 13
    assert [item.title for item in home.timeline.items[:3]] == ["事件-00", "事件-01", "事件-02"]
    assert all(item.is_published for item in home.timeline.items)

    assert len(home.reports.items) == 5
    assert home.reports.total_count == 5
    assert home.module_badges.reports.unread_count == 5
    assert [item.classification for item in home.reports.items] == [
        "internal",
        "core",
        "internal",
        "core",
        "internal",
    ]
    assert str(restricted_draft.id) not in {str(item.id) for item in home.reports.items}
    expected_visible_report_ids = [
        report_ids[6],
        report_ids[5],
        report_ids[3],
        report_ids[2],
        report_ids[0],
    ]
    assert [str(item.id) for item in home.reports.items] == expected_visible_report_ids


async def test_home_router_returns_empty_state_with_explicit_badge_semantics(
    home_client: AsyncClient,
) -> None:
    """首页在无内容时也应返回稳定空结构和未读计数语义。"""
    response = await home_client.get("/api/v1/home", params={"trade_date": "2026-08-19"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["trade_date"] == "2026-08-19"
    assert payload["summary_brief"] is None
    assert payload["timeline"]["items"] == []
    assert payload["timeline"]["total_count"] == 0
    assert payload["reports"]["items"] == []
    assert payload["reports"]["total_count"] == 0
    assert payload["module_badges"]["timeline"] == {
        "total_count": 0,
        "unread_count": 0,
        "unread_count_semantics": "tracked",
    }
    assert payload["module_badges"]["reports"] == {
        "total_count": 0,
        "unread_count": 0,
        "unread_count_semantics": "tracked",
    }
