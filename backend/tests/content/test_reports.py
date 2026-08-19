"""研报模块测试。"""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.errors import AppError


async def test_report_listing_supports_search_pagination_and_classification_filter(
    db_session: object,
) -> None:
    """研报列表应支持关键词搜索、分页，并按密级过滤且不返回草稿。"""
    report_service_cls = __import__(
        "app.modules.reports.services", fromlist=["ReportService"]
    ).ReportService
    report_create_cls = __import__(
        "app.modules.reports.schemas", fromlist=["ReportCreate"]
    ).ReportCreate

    service = report_service_cls(db_session)

    internal = await service.create_report(
        report_create_cls(
            title="算力链周报",
            summary="跟踪北美云厂商资本开支。",
            body="英伟达链和液冷链条延续高景气，算力需求稳步提升。",
            tags=["AI", "算力"],
            classification="internal",
            author_id=str(uuid4()),
        )
    )
    await service.publish_report(internal.id, publisher_id=str(uuid4()))

    core = await service.create_report(
        report_create_cls(
            title="半导体设备深度",
            summary="聚焦国产替代与交付周期。",
            body="半导体设备订单与算力链扩产同步改善。",
            tags=["半导体", "算力"],
            classification="core",
            author_id=str(uuid4()),
        )
    )
    await service.publish_report(core.id, publisher_id=str(uuid4()))

    restricted = await service.create_report(
        report_create_cls(
            title="Restricted 供应链纪要",
            summary="高敏感渠道反馈。",
            body="仅限受限研判，包含算力链核心客户反馈。",
            tags=["纪要", "算力"],
            classification="restricted",
            author_id=str(uuid4()),
        )
    )
    await service.publish_report(restricted.id, publisher_id=str(uuid4()))

    draft = await service.create_report(
        report_create_cls(
            title="草稿纪要",
            summary="不应返回给普通读取。",
            body="算力链草稿。",
            tags=["草稿"],
            classification="internal",
            author_id=str(uuid4()),
        )
    )

    internal_page = await service.list_reports(
        keyword="算力",
        viewer_level=10,
        page=1,
        page_size=10,
    )
    assert internal_page.total == 1
    assert [item.id for item in internal_page.items] == [internal.id]
    assert all(item.status == "published" for item in internal_page.items)
    assert all(item.id != draft.id for item in internal_page.items)

    restricted_page = await service.list_reports(
        keyword="算力",
        viewer_level=30,
        page=1,
        page_size=2,
    )
    assert restricted_page.total == 3
    assert len(restricted_page.items) == 2
    assert [item.title for item in restricted_page.items] == [
        "Restricted 供应链纪要",
        "半导体设备深度",
    ]


async def test_report_router_returns_404_for_unknown_resource(
    content_client: AsyncClient,
) -> None:
    """查询不存在的研报详情时，应返回404。"""
    response = await content_client.get(f"/api/v1/reports/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "REPORT_NOT_FOUND"


async def test_report_update_rejects_cross_author_edit(db_session: object) -> None:
    """普通研究员不得横向修改其他作者的研报草稿。"""
    report_service_cls = __import__(
        "app.modules.reports.services", fromlist=["ReportService"]
    ).ReportService
    schemas = __import__("app.modules.reports.schemas", fromlist=["ReportCreate"])
    service = report_service_cls(db_session)
    report = await service.create_report(
        schemas.ReportCreate(
            title="作者边界测试",
            summary="摘要",
            body="正文",
            author_id=str(uuid4()),
        )
    )

    with pytest.raises(AppError) as error:
        await service.update_report(
            report.id,
            schemas.ReportUpdate(summary="越权修改"),
            actor_id=str(uuid4()),
        )

    assert error.value.code == "REPORT_EDIT_FORBIDDEN"
