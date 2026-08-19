"""研报服务。"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.base import utc_now
from app.modules.reports.access import (
    PUBLIC_REPORT_STATUSES,
    can_access_level,
    classification_to_level,
)
from app.modules.reports.models import Report
from app.modules.reports.schemas import (
    ReportCreate,
    ReportListResponse,
    ReportRead,
    ReportUpdate,
)


class ReportService:
    """封装研报创建、更新、检索与发布逻辑。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_report(self, payload: ReportCreate) -> ReportRead:
        """创建研报草稿。"""
        record = Report(
            title=payload.title,
            summary=payload.summary,
            body=payload.body,
            tags=payload.tags,
            classification=payload.classification,
            classification_level=classification_to_level(payload.classification),
            status="draft",
            author_id=payload.author_id,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def update_report(
        self,
        report_id: UUID,
        payload: ReportUpdate,
        *,
        actor_id: str | None = None,
        allow_edit_any: bool = False,
    ) -> ReportRead:
        """更新草稿研报。

        已发布研报不允许原地修改，避免客户端看到“标题没变但内容被覆盖”的历史错乱。
        """
        record = await self._require_report(report_id)
        if actor_id is not None and record.author_id != actor_id and not allow_edit_any:
            raise AppError(
                code="REPORT_EDIT_FORBIDDEN",
                message="只有作者或高级编辑可以修改该研报",
                status_code=403,
            )
        if record.status != "draft":
            raise AppError(
                code="REPORT_STATUS_TRANSITION_INVALID",
                message="已发布研报不允许直接修改，请新建草稿",
                status_code=409,
                details={"current_status": record.status},
            )

        if payload.title is not None:
            record.title = payload.title
        if payload.summary is not None:
            record.summary = payload.summary
        if payload.body is not None:
            record.body = payload.body
        if payload.tags is not None:
            record.tags = payload.tags
        if payload.classification is not None:
            record.classification = payload.classification
            record.classification_level = classification_to_level(payload.classification)

        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def publish_report(self, report_id: UUID, publisher_id: str) -> ReportRead:
        """发布草稿研报。"""
        record = await self._require_report(report_id)
        if record.status != "draft":
            raise AppError(
                code="REPORT_STATUS_TRANSITION_INVALID",
                message="只有草稿研报可以发布",
                status_code=409,
                details={"current_status": record.status},
            )
        record.status = "published"
        record.publisher_id = publisher_id
        record.published_at = utc_now()
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def get_report(
        self,
        report_id: UUID,
        *,
        viewer_level: int,
        include_unpublished: bool = False,
    ) -> ReportRead:
        """读取单篇研报。"""
        record = await self._require_report(report_id)
        self._ensure_visible(
            record,
            viewer_level=viewer_level,
            include_unpublished=include_unpublished,
        )
        return self._to_read_model(record)

    async def list_reports(
        self,
        *,
        viewer_level: int,
        page: int = 1,
        page_size: int = 20,
        keyword: str | None = None,
        include_unpublished: bool = False,
    ) -> ReportListResponse:
        """分页列出研报，并按关键词全文检索。"""
        offset = (page - 1) * page_size
        filters = [Report.classification_level <= viewer_level]
        if not include_unpublished:
            filters.append(Report.status.in_(tuple(PUBLIC_REPORT_STATUSES)))
        if keyword:
            pattern = f"%{keyword.strip()}%"
            filters.append(
                or_(
                    Report.title.ilike(pattern),
                    Report.summary.ilike(pattern),
                    Report.body.ilike(pattern),
                    cast(Report.tags, String).ilike(pattern),
                )
            )

        total_statement = select(func.count()).select_from(Report).where(*filters)
        data_statement = (
            select(Report)
            .where(*filters)
            .order_by(Report.published_at.desc().nullslast(), Report.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )

        total = int((await self.session.scalar(total_statement)) or 0)
        rows = (await self.session.scalars(data_statement)).all()
        return ReportListResponse(
            items=[self._to_read_model(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def _require_report(self, report_id: UUID) -> Report:
        """读取研报，不存在则抛404。"""
        record = await self.session.get(Report, report_id)
        if record is None:
            raise AppError(
                code="REPORT_NOT_FOUND",
                message="研报不存在",
                status_code=404,
                details={"report_id": str(report_id)},
            )
        return record

    def _ensure_visible(
        self,
        record: Report,
        *,
        viewer_level: int,
        include_unpublished: bool,
    ) -> None:
        """校验读取权限与公开状态。"""
        if not can_access_level(record.classification_level, viewer_level):
            raise AppError(code="REPORT_NOT_FOUND", message="研报不存在", status_code=404)
        if not include_unpublished and record.status not in PUBLIC_REPORT_STATUSES:
            raise AppError(code="REPORT_NOT_FOUND", message="研报不存在", status_code=404)

    @staticmethod
    def _to_read_model(record: Report) -> ReportRead:
        """将数据库模型转换为输出Schema。"""
        return ReportRead.model_validate(record)
