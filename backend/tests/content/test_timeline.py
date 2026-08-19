"""时间线模块测试。"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4


async def test_timeline_only_returns_published_events_and_runtime_status(
    db_session: object,
) -> None:
    """按日期查询时间线时，只返回已发布事件，并正确计算事件状态。"""
    timeline_service_cls = __import__(
        "app.modules.timeline.services", fromlist=["TimelineService"]
    ).TimelineService
    event_create_cls = __import__(
        "app.modules.timeline.schemas", fromlist=["TimelineEventCreate"]
    ).TimelineEventCreate

    service = timeline_service_cls(db_session)
    base_time = datetime(2026, 8, 19, 9, 30, tzinfo=UTC)
    linked_brief_id = uuid4()

    await service.create_event(
        event_create_cls(
            title="盘前电话会",
            description="盘前沟通经营指引。",
            event_date=date(2026, 8, 19),
            starts_at=base_time + timedelta(hours=1),
            ends_at=base_time + timedelta(hours=2),
            source="IR",
            is_published=True,
            target_type="brief",
            target_id=str(linked_brief_id),
        )
    )
    await service.create_event(
        event_create_cls(
            title="进行中的策略会",
            description="更新仓位观点。",
            event_date=date(2026, 8, 19),
            starts_at=base_time - timedelta(minutes=15),
            ends_at=base_time + timedelta(minutes=45),
            source="Desk",
            is_published=True,
        )
    )
    await service.create_event(
        event_create_cls(
            title="未发布草稿",
            description="不应对外可见。",
            event_date=date(2026, 8, 19),
            starts_at=base_time - timedelta(hours=2),
            ends_at=base_time - timedelta(hours=1),
            source="Draft",
            is_published=False,
        )
    )

    results = await service.list_events_by_date(date(2026, 8, 19), now=base_time)

    assert [item.title for item in results] == ["进行中的策略会", "盘前电话会"]
    assert [item.runtime_status for item in results] == ["ongoing", "upcoming"]
    assert all(item.is_published for item in results)
    assert results[1].target_type == "brief"
    assert results[1].target_id == str(linked_brief_id)
