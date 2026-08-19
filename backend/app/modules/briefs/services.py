"""盘前早报服务。"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.base import utc_now
from app.modules.briefs.models import Brief
from app.modules.briefs.schemas import (
    BriefCreate,
    BriefListResponse,
    BriefRead,
    BriefReturnToDraftRequest,
    BriefUpdate,
)
from app.modules.reports.access import (
    PUBLIC_BRIEF_STATUSES,
    can_access_level,
    classification_to_level,
)


class BriefService:
    """盘前早报的核心业务逻辑。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_brief(self, payload: BriefCreate) -> BriefRead:
        """创建草稿早报。"""
        record = Brief(
            title=payload.title,
            brief_date=payload.brief_date,
            summary=payload.summary,
            payload=payload.payload.model_dump(),
            classification=payload.classification,
            classification_level=classification_to_level(payload.classification),
            status="draft",
            version=1,
            author_id=payload.author_id,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def import_and_publish(
        self,
        payload: BriefCreate,
        *,
        publisher_id: str,
    ) -> tuple[BriefRead, bool]:
        """把本地导入的日报直接发布；同文件重传保持幂等。"""
        existing_rows = list(
            (
                await self.session.scalars(
                    select(Brief)
                    .where(Brief.brief_date == payload.brief_date)
                    .order_by(Brief.version.desc(), Brief.updated_at.desc())
                )
            ).all()
        )
        source_hash = payload.payload.source.sha256 if payload.payload.source else None
        for existing in existing_rows:
            existing_source = existing.payload.get("source") if existing.payload else None
            existing_hash = (
                existing_source.get("sha256") if isinstance(existing_source, dict) else None
            )
            if (
                existing.status == "published"
                and source_hash is not None
                and existing_hash == source_hash
            ):
                return self._to_read_model(existing), False

        now = utc_now()
        for existing in existing_rows:
            if existing.status == "published":
                existing.status = "archived"
                existing.archived_by = publisher_id
                existing.archive_reason = "同日期新上传版本已发布"
                existing.archived_at = now

        next_version = max((item.version for item in existing_rows), default=0) + 1
        record = Brief(
            title=payload.title,
            brief_date=payload.brief_date,
            summary=payload.summary,
            payload=payload.payload.model_dump(),
            classification=payload.classification,
            classification_level=classification_to_level(payload.classification),
            status="published",
            version=next_version,
            author_id=payload.author_id,
            publisher_id=publisher_id,
            published_at=now,
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record), True

    async def update_brief(
        self,
        brief_id: UUID,
        payload: BriefUpdate,
        *,
        actor_id: str | None = None,
        allow_edit_any: bool = False,
    ) -> BriefRead:
        """更新草稿或审核中的早报。

        审核中的早报允许补充内容，但不允许越过审核流程直接变更到发布态。
        """
        record = await self._require_brief(brief_id)
        self._ensure_status_allowed(record.status, allowed={"draft", "reviewing"})
        if actor_id is not None and record.author_id != actor_id and not allow_edit_any:
            raise AppError(
                code="BRIEF_EDIT_FORBIDDEN",
                message="只有作者或高级编辑可以修改该早报",
                status_code=403,
            )

        changed = False
        if payload.title is not None and payload.title != record.title:
            record.title = payload.title
            changed = True
        if payload.summary is not None and payload.summary != record.summary:
            record.summary = payload.summary
            changed = True
        if payload.payload is not None:
            dumped_payload = payload.payload.model_dump()
            if dumped_payload != record.payload:
                record.payload = dumped_payload
                changed = True
        if payload.classification is not None and payload.classification != record.classification:
            record.classification = payload.classification
            record.classification_level = classification_to_level(payload.classification)
            changed = True

        if changed:
            record.version += 1

        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def submit_for_review(
        self,
        brief_id: UUID,
        reviewer_id: str,
        review_notes: str | None = None,
        actor_id: str | None = None,
        allow_edit_any: bool = False,
    ) -> BriefRead:
        """把草稿送审。"""
        record = await self._require_brief(brief_id)
        self._ensure_status_allowed(record.status, allowed={"draft"})
        if actor_id is not None and record.author_id != actor_id and not allow_edit_any:
            raise AppError(
                code="BRIEF_REVIEW_SUBMIT_FORBIDDEN",
                message="只有作者或高级编辑可以提交该早报审核",
                status_code=403,
            )
        record.status = "reviewing"
        record.reviewer_id = reviewer_id
        record.review_notes = review_notes
        record.review_requested_at = utc_now()
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def return_to_draft(
        self,
        brief_id: UUID,
        payload: BriefReturnToDraftRequest,
        *,
        actor_id: str | None = None,
        allow_review_any: bool = False,
    ) -> BriefRead:
        """审核不通过时退回草稿。"""
        record = await self._require_brief(brief_id)
        self._ensure_status_allowed(record.status, allowed={"reviewing"})
        if actor_id is not None and record.reviewer_id != actor_id and not allow_review_any:
            raise AppError(
                code="BRIEF_REVIEW_FORBIDDEN",
                message="只有指派审核人或审核管理员可以退回该早报",
                status_code=403,
            )
        record.status = "draft"
        record.review_notes = payload.review_notes
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def publish_brief(self, brief_id: UUID, publisher_id: str) -> BriefRead:
        """发布审核通过的早报。"""
        record = await self._require_brief(brief_id)
        self._ensure_status_allowed(record.status, allowed={"reviewing"})
        record.status = "published"
        record.publisher_id = publisher_id
        record.published_at = utc_now()
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def archive_brief(self, brief_id: UUID, archived_by: str, reason: str) -> BriefRead:
        """归档已发布早报。"""
        record = await self._require_brief(brief_id)
        self._ensure_status_allowed(record.status, allowed={"published"})
        record.status = "archived"
        record.archived_by = archived_by
        record.archive_reason = reason
        record.archived_at = utc_now()
        await self.session.commit()
        await self.session.refresh(record)
        return self._to_read_model(record)

    async def get_brief(
        self,
        brief_id: UUID,
        *,
        viewer_level: int,
        include_unpublished: bool = False,
    ) -> BriefRead:
        """读取单篇早报。

        普通读取路径只允许看到已发布/已归档内容，草稿和审核中内容一律视为不存在，
        避免客户端通过探测ID猜测内部草稿。
        """
        record = await self._require_brief(brief_id)
        self._ensure_visible(
            record,
            viewer_level=viewer_level,
            include_unpublished=include_unpublished,
        )
        return self._to_read_model(record)

    async def list_briefs(
        self,
        *,
        viewer_level: int,
        page: int = 1,
        page_size: int = 20,
        include_unpublished: bool = False,
    ) -> BriefListResponse:
        """分页读取早报。"""
        offset = (page - 1) * page_size
        filters = [Brief.classification_level <= viewer_level]
        if not include_unpublished:
            filters.append(Brief.status.in_(tuple(PUBLIC_BRIEF_STATUSES)))

        total_statement = select(func.count()).select_from(Brief).where(*filters)
        data_statement = (
            select(Brief)
            .where(*filters)
            .order_by(Brief.brief_date.desc(), Brief.updated_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        total = int((await self.session.scalar(total_statement)) or 0)
        rows = (await self.session.scalars(data_statement)).all()
        return BriefListResponse(
            items=[self._to_read_model(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def _require_brief(self, brief_id: UUID) -> Brief:
        """读取早报，不存在则抛404。"""
        record = await self.session.get(Brief, brief_id)
        if record is None:
            raise AppError(
                code="BRIEF_NOT_FOUND",
                message="早报不存在",
                status_code=404,
                details={"brief_id": str(brief_id)},
            )
        return record

    def _ensure_status_allowed(self, current_status: str, *, allowed: set[str]) -> None:
        """统一校验状态流。"""
        if current_status not in allowed:
            raise AppError(
                code="BRIEF_STATUS_TRANSITION_INVALID",
                message="当前早报状态不允许执行该操作",
                status_code=409,
                details={"current_status": current_status, "allowed_statuses": sorted(allowed)},
            )

    def _ensure_visible(
        self,
        record: Brief,
        *,
        viewer_level: int,
        include_unpublished: bool,
    ) -> None:
        """校验读取权限与可见状态。"""
        if not can_access_level(record.classification_level, viewer_level):
            raise AppError(code="BRIEF_NOT_FOUND", message="早报不存在", status_code=404)
        if not include_unpublished and record.status not in PUBLIC_BRIEF_STATUSES:
            raise AppError(code="BRIEF_NOT_FOUND", message="早报不存在", status_code=404)

    @staticmethod
    def _to_read_model(record: Brief) -> BriefRead:
        """将数据库模型转换为输出Schema。"""
        return BriefRead.model_validate(record)
