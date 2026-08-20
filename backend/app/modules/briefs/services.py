"""盘前早报服务。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.base import utc_now
from app.modules.briefs.models import Brief
from app.modules.briefs.schemas import (
    AdminBriefListResponse,
    AdminBriefRead,
    BriefCreate,
    BriefListResponse,
    BriefRead,
    BriefReturnToDraftRequest,
    BriefStatus,
    BriefUpdate,
)
from app.modules.reports.access import (
    PUBLIC_BRIEF_STATUSES,
    can_access_level,
    classification_to_level,
)


@dataclass(slots=True)
class AdminBriefListQuery:
    """后台日报列表筛选参数。"""

    page: int = 1
    page_size: int = 20
    status: BriefStatus | None = None
    query: str | None = None
    date_from: date | None = None
    date_to: date | None = None


class BriefService:
    """盘前早报的核心业务逻辑。"""

    def __init__(self, session: AsyncSession, *, storage_root: str | Path | None = None) -> None:
        self.session = session
        self.storage_root = Path(storage_root).expanduser().resolve() if storage_root else None

    async def create_brief(self, payload: BriefCreate) -> BriefRead:
        """创建草稿早报。"""
        record = Brief(
            title=payload.title,
            brief_date=payload.brief_date,
            summary=payload.summary,
            payload=payload.payload.model_dump(),
            source_sha256=payload.payload.source.sha256 if payload.payload.source else None,
            source_filename=payload.source_filename
            or (payload.payload.source.filename if payload.payload.source else None),
            source_storage_key=payload.source_storage_key,
            source_size_bytes=payload.source_size_bytes,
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
        source_filename: str | None = None,
        source_bytes: bytes | None = None,
    ) -> tuple[AdminBriefRead, bool]:
        """把本地导入的日报串行发布；并发冲突时重新读取最新版本。"""
        for attempt in range(3):
            try:
                return await self._import_and_publish_once(
                    payload,
                    publisher_id=publisher_id,
                    source_filename=source_filename,
                    source_bytes=source_bytes,
                )
            except IntegrityError as error:
                await self.session.rollback()
                if attempt == 2:
                    raise AppError(
                        code="BRIEF_IMPORT_CONFLICT",
                        message="同日期日报正在发布，请稍后重试",
                        status_code=409,
                    ) from error
        raise AssertionError("unreachable")  # pragma: no cover

    async def _import_and_publish_once(
        self,
        payload: BriefCreate,
        *,
        publisher_id: str,
        source_filename: str | None,
        source_bytes: bytes | None,
    ) -> tuple[AdminBriefRead, bool]:
        """在单个事务中完成一次版本检查、旧版归档和新版发布。"""
        existing_rows = list(
            (
                await self.session.scalars(
                    select(Brief)
                    .where(Brief.brief_date == payload.brief_date)
                    .order_by(Brief.version.desc(), Brief.updated_at.desc())
                    .with_for_update()
                )
            ).all()
        )
        imported_rows = [
            existing
            for existing in existing_rows
            if existing.source_sha256 or self._payload_source_hash(existing.payload)
        ]
        source_hash = payload.payload.source.sha256 if payload.payload.source else None
        for existing in imported_rows:
            existing_hash = existing.source_sha256 or self._payload_source_hash(existing.payload)
            if source_hash is None or existing_hash != source_hash:
                continue
            if existing.status == "published":
                return self._to_admin_read_model(existing), False
            raise AppError(
                code="BRIEF_IMPORT_STALE_REPLAY",
                message="该文件已作为旧版本导入，不能重新覆盖当前日报",
                status_code=409,
                details={"existing_version": existing.version},
            )

        now = utc_now()
        for existing in imported_rows:
            if existing.status == "published":
                existing.status = "archived"
                existing.archived_by = publisher_id
                existing.archive_reason = "同日期新上传版本已发布"
                existing.archived_at = now
        if imported_rows:
            # 先落库归档状态，避免部分唯一索引在同一 flush 中先检查新 INSERT。
            await self.session.flush()

        next_version = max((item.version for item in imported_rows), default=0) + 1
        source_storage_key: str | None = None
        source_size_bytes: int | None = None
        if source_hash and source_filename and source_bytes is not None:
            source_storage_key, source_size_bytes = self._persist_source_file(
                brief_date=payload.brief_date,
                source_hash=source_hash,
                source_bytes=source_bytes,
            )
        record = Brief(
            title=payload.title,
            brief_date=payload.brief_date,
            summary=payload.summary,
            payload=payload.payload.model_dump(),
            source_sha256=source_hash,
            source_filename=source_filename,
            source_storage_key=source_storage_key,
            source_size_bytes=source_size_bytes,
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
        return self._to_admin_read_model(record), True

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
                record.source_sha256 = (
                    payload.payload.source.sha256 if payload.payload.source else None
                )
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

    async def list_admin_briefs(
        self,
        *,
        viewer_level: int,
        query: AdminBriefListQuery,
    ) -> AdminBriefListResponse:
        """后台分页读取全部状态日报。"""
        offset = (query.page - 1) * query.page_size
        filters = [Brief.classification_level <= viewer_level]
        if query.status is not None:
            filters.append(Brief.status == query.status)
        if query.date_from is not None:
            filters.append(Brief.brief_date >= query.date_from)
        if query.date_to is not None:
            filters.append(Brief.brief_date <= query.date_to)
        if query.query:
            pattern = f"%{query.query.strip()}%"
            filters.append(
                or_(
                    Brief.title.ilike(pattern),
                    Brief.summary.ilike(pattern),
                    Brief.source_filename.ilike(pattern),
                )
            )

        total_statement = select(func.count()).select_from(Brief).where(*filters)
        data_statement = (
            select(Brief)
            .where(*filters)
            .order_by(
                Brief.brief_date.desc(),
                Brief.published_at.desc(),
                Brief.updated_at.desc(),
            )
            .offset(offset)
            .limit(query.page_size)
        )
        total = int((await self.session.scalar(total_statement)) or 0)
        rows = list((await self.session.scalars(data_statement)).all())
        return AdminBriefListResponse(
            items=[self._to_admin_read_model(row) for row in rows],
            total=total,
            page=query.page,
            page_size=query.page_size,
        )

    async def get_admin_brief(
        self,
        brief_id: UUID,
        *,
        viewer_level: int,
    ) -> AdminBriefRead:
        """后台读取单篇日报详情，允许查看全部状态。"""
        record = await self._require_brief(brief_id)
        self._ensure_visible(record, viewer_level=viewer_level, include_unpublished=True)
        return self._to_admin_read_model(record)

    async def get_source_download(
        self,
        brief_id: UUID,
        *,
        viewer_level: int,
    ) -> tuple[Brief, Path]:
        """返回后台下载原始 HTML 所需的记录与磁盘路径。"""
        record = await self._require_brief(brief_id)
        self._ensure_visible(record, viewer_level=viewer_level, include_unpublished=True)
        if not record.source_storage_key:
            raise AppError(
                code="BRIEF_SOURCE_NOT_AVAILABLE",
                message="该日报没有可下载的原始文件",
                status_code=404,
            )
        file_path = self._resolve_source_path(record.source_storage_key)
        if not file_path.is_file():
            raise AppError(
                code="BRIEF_SOURCE_FILE_MISSING",
                message="原始文件不存在，请重新上传日报",
                status_code=404,
            )
        return record, file_path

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

    def _persist_source_file(
        self,
        *,
        brief_date: date,
        source_hash: str,
        source_bytes: bytes,
    ) -> tuple[str, int]:
        """将导入原始 HTML 落盘到统一存储目录。"""
        storage_key = Path("briefs") / brief_date.isoformat() / f"{source_hash}.html"
        target_path = self._resolve_source_path(storage_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            dir=target_path.parent,
            prefix=f"{source_hash}-",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_file.write(source_bytes)
            temp_path = Path(temp_file.name)
        temp_path.replace(target_path)
        return storage_key.as_posix(), len(source_bytes)

    def _resolve_source_path(self, storage_key: str | Path) -> Path:
        """把存储键安全解析到后台文件目录，阻止路径穿越。"""
        if self.storage_root is None:
            raise AppError(
                code="BRIEF_SOURCE_STORAGE_UNCONFIGURED",
                message="原始文件存储目录未配置",
                status_code=500,
            )
        root = self.storage_root
        candidate = (root / Path(storage_key)).resolve()
        if root not in candidate.parents and candidate != root:
            raise AppError(
                code="BRIEF_SOURCE_PATH_INVALID",
                message="原始文件路径非法",
                status_code=400,
            )
        return candidate

    @staticmethod
    def _to_read_model(record: Brief) -> BriefRead:
        """将数据库模型转换为输出Schema。"""
        return BriefRead.model_validate(record)

    @staticmethod
    def _to_admin_read_model(record: Brief) -> AdminBriefRead:
        """将数据库模型转换为后台输出 Schema。"""
        return AdminBriefRead.model_validate(record)

    @staticmethod
    def _payload_source_hash(payload: dict[str, object]) -> str | None:
        """兼容迁移前已存入 JSON、但独立哈希列仍为空的导入记录。"""
        source = payload.get("source")
        if not isinstance(source, dict):
            return None
        value = source.get("sha256")
        return value if isinstance(value, str) else None
