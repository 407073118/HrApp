"""文档解析、入库与检索服务。"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.modules.chat.access import AccessContext, ClearanceLevel
from app.modules.documents.embeddings import EmbeddingProvider
from app.modules.documents.models import EMBEDDING_DIMENSIONS, Document, DocumentChunk
from app.modules.documents.parser import DocumentParser, ParsedDocument
from app.modules.documents.splitter import split_document

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+")


@dataclass(slots=True)
class RetrievalQuery:
    """检索参数。"""

    query: str
    top_k: int = 5


@dataclass(slots=True)
class DocumentListQuery:
    """文档列表分页参数。"""

    page: int = 1
    page_size: int = 20


@dataclass(slots=True)
class RetrievedChunk:
    """命中的文档分块。"""

    document: Document
    chunk: DocumentChunk
    score: float
    lexical_score: int
    vector_score: float | None = None

    @property
    def snippet(self) -> str:
        """返回可直接暴露给聊天引用的摘录。"""
        return self.chunk.content


class DocumentService:
    """文档处理与检索入口。"""

    def __init__(
        self,
        session: AsyncSession,
        *,
        parser: DocumentParser | None = None,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self.session = session
        self.parser = parser or DocumentParser()
        self.embedding_provider = embedding_provider

    async def ingest_bytes(
        self,
        *,
        filename: str,
        content_type: str,
        payload: bytes,
        owner_user_id: str | None,
        classification: int | ClearanceLevel,
        allowed_user_ids: list[str] | None = None,
        allowed_group_ids: list[str] | None = None,
        allow_external_llm: bool = False,
        chunk_size: int = 1200,
        chunk_overlap: int = 120,
    ) -> Document:
        """解析文档、生成稳定分块并持久化。"""
        parsed = self.parser.parse(filename=filename, content_type=content_type, payload=payload)
        chunks = split_document(parsed, max_chars=chunk_size, overlap_chars=chunk_overlap)
        if not chunks:
            raise AppError(code="EMPTY_DOCUMENT", message="文档未生成有效分块", status_code=400)

        document = Document(
            filename=filename,
            title=self._resolve_title(filename=filename, parsed=parsed),
            source_type=parsed.source_type,
            mime_type=parsed.mime_type,
            owner_user_id=owner_user_id,
            classification=int(ClearanceLevel.from_value(classification)),
            allowed_user_ids=list(allowed_user_ids or []),
            allowed_group_ids=list(allowed_group_ids or []),
            text_content=parsed.full_text,
            page_count=parsed.page_count,
            extraction_metadata=parsed.metadata,
            allow_external_llm=allow_external_llm,
        )
        for chunk in chunks:
            document.chunks.append(
                DocumentChunk(
                    sequence=chunk.sequence,
                    content=chunk.content,
                    page_number=chunk.page_number,
                    section_path=chunk.section_path,
                    start_offset=chunk.start_offset,
                    end_offset=chunk.end_offset,
                )
            )

        if self.embedding_provider is not None:
            self._ensure_provider_dimensions(self.embedding_provider.dimensions)
            await self._attach_embeddings(document.chunks)

        self.session.add(document)
        await self.session.commit()
        await self.session.refresh(document, attribute_names=["chunks"])
        return document

    async def search_chunks(
        self,
        query: RetrievalQuery,
        *,
        access: AccessContext,
    ) -> list[RetrievedChunk]:
        """先做密级预过滤，再在 Python 层执行权限与相关性排序。

        这里刻意把细粒度 allow-list 判定放在应用层，是为了兼容 SQLite 测试环境，
        同时避免在不同数据库上为 JSON 包含关系编写两套不一致的 SQL。
        """
        normalized_query = query.query.strip()
        if not normalized_query:
            raise AppError(code="INVALID_QUERY", message="检索词不能为空", status_code=400)

        statement = (
            select(DocumentChunk)
            .join(Document)
            .options(selectinload(DocumentChunk.document))
            .where(Document.classification <= int(access.clearance))
        )
        chunk_rows = (await self.session.scalars(statement)).all()

        query_embedding: list[float] | None = None
        if self.embedding_provider is not None and self._has_any_embedding(chunk_rows):
            self._ensure_provider_dimensions(self.embedding_provider.dimensions)
            vectors = await self.embedding_provider.embed_texts([normalized_query])
            query_embedding = self._validate_vector(vectors[0])

        matches: list[RetrievedChunk] = []
        for chunk in chunk_rows:
            document = chunk.document
            if not self._can_access(document, access):
                continue
            lexical_score = self._score_text(chunk.content, normalized_query)
            vector_score = self._score_vector(chunk.embedding, query_embedding)
            score = self._hybrid_score(lexical_score, vector_score)
            if score <= 0:
                continue
            matches.append(
                RetrievedChunk(
                    document=document,
                    chunk=chunk,
                    score=score,
                    lexical_score=lexical_score,
                    vector_score=vector_score,
                )
            )

        matches.sort(
            key=lambda item: (
                -item.score,
                -(item.vector_score or 0.0),
                -item.lexical_score,
                item.chunk.sequence,
                item.document.filename,
            )
        )
        return matches[: query.top_k]

    async def list_documents(
        self,
        query: DocumentListQuery,
        *,
        access: AccessContext,
    ) -> tuple[list[Document], int]:
        """分页返回当前主体可见的文档元数据。"""
        statement = (
            select(Document)
            .options(selectinload(Document.chunks))
            .where(Document.classification <= int(access.clearance))
            .order_by(Document.created_at.desc(), Document.filename.asc())
        )
        documents = list((await self.session.scalars(statement)).all())
        visible_documents = [
            document for document in documents if self._can_access(document, access)
        ]
        start = (query.page - 1) * query.page_size
        end = start + query.page_size
        return visible_documents[start:end], len(visible_documents)

    async def get_document(
        self,
        *,
        document_id: UUID,
        access: AccessContext,
    ) -> Document:
        """读取单篇文档详情。"""
        statement = (
            select(Document)
            .options(selectinload(Document.chunks))
            .where(Document.id == document_id)
        )
        document = await self.session.scalar(statement)
        if document is None or not self._can_access(document, access):
            raise AppError(code="DOCUMENT_NOT_FOUND", message="文档不存在", status_code=404)
        return document

    async def delete_document(
        self,
        *,
        document_id: UUID,
        access: AccessContext,
        allow_delete_any: bool = False,
    ) -> None:
        """只允许文档所有者或全局文档管理员删除资料。"""
        document = await self.get_document(document_id=document_id, access=access)
        if document.owner_user_id != access.user_id and not allow_delete_any:
            raise AppError(
                code="DOCUMENT_DELETE_FORBIDDEN",
                message="只有文档所有者或文档管理员可以删除该资料",
                status_code=403,
            )
        await self.session.execute(delete(Document).where(Document.id == document.id))
        await self.session.commit()

    def _resolve_title(self, *, filename: str, parsed: ParsedDocument) -> str:
        """优先使用显式标题，否则退回文件名。"""
        return parsed.title or filename

    def _can_access(self, document: Document, access: AccessContext) -> bool:
        """执行群组、用户和所有者三类权限校验。"""
        if document.classification > int(access.clearance):
            return False
        if document.owner_user_id and document.owner_user_id == access.user_id:
            return True
        if access.user_id in set(document.allowed_user_ids):
            return True
        if set(document.allowed_group_ids) & access.group_ids:
            return True
        return not document.allowed_user_ids and not document.allowed_group_ids

    def _score_text(self, content: str, query: str) -> int:
        """对中英文查询使用稳定的轻量相关性评分。"""
        haystack = content.lower()
        score = 0
        for token in self._expand_tokens(query):
            score += haystack.count(token.lower())
        return score

    def _expand_tokens(self, query: str) -> set[str]:
        """把连续中文扩展为双字切片，以兼容没有空格的问句。"""
        tokens: set[str] = set()
        for raw_token in TOKEN_PATTERN.findall(query):
            token = raw_token.strip()
            if not token:
                continue
            tokens.add(token)
            if any("\u4e00" <= char <= "\u9fff" for char in token) and len(token) > 2:
                tokens.update(token[index : index + 2] for index in range(len(token) - 1))
        return tokens

    async def _attach_embeddings(self, chunks: list[DocumentChunk]) -> None:
        """分批为文档分块生成向量。

        这里使用显式分批而不是把所有分块一次性提交给 provider，
        是为了兼容上游接口的批量限制，并保证大文档也能稳定入库。
        """
        provider = self.embedding_provider
        if provider is None or not chunks:
            return

        batch_size = provider.max_batch_size
        if batch_size <= 0:
            raise AppError(
                code="EMBEDDING_BATCH_TOO_LARGE",
                message="向量 provider 的批量配置不合法",
                status_code=500,
                details={"max_batch_size": batch_size},
            )

        for index in range(0, len(chunks), batch_size):
            batch = chunks[index : index + batch_size]
            embeddings = await provider.embed_texts([chunk.content for chunk in batch])
            if len(embeddings) != len(batch):
                raise AppError(
                    code="EMBEDDING_PROVIDER_ERROR",
                    message="向量服务返回数量与分块数量不一致",
                    status_code=502,
                    details={"expected": len(batch), "actual": len(embeddings)},
                )
            for chunk, embedding in zip(batch, embeddings, strict=True):
                chunk.embedding = self._validate_vector(embedding)

    def _ensure_provider_dimensions(self, dimensions: int) -> None:
        """确保 provider 维度与系统落库维度一致。"""
        if dimensions != EMBEDDING_DIMENSIONS:
            raise AppError(
                code="EMBEDDING_DIMENSION_MISMATCH",
                message="Embedding 维度与数据库字段定义不一致",
                status_code=500,
                details={"expected": EMBEDDING_DIMENSIONS, "actual": dimensions},
            )

    def _validate_vector(self, vector: list[float]) -> list[float]:
        """校验向量长度，避免 SQLite JSON 列吞掉非法维度。"""
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise AppError(
                code="EMBEDDING_DIMENSION_MISMATCH",
                message="Embedding 向量维度不符合系统要求",
                status_code=502,
                details={"expected": EMBEDDING_DIMENSIONS, "actual": len(vector)},
            )
        return vector

    def _has_any_embedding(self, chunks: Sequence[DocumentChunk]) -> bool:
        """判断候选集中是否存在可参与混合排序的向量。"""
        return any(chunk.embedding for chunk in chunks)

    def _score_vector(
        self,
        chunk_embedding: list[float] | None,
        query_embedding: list[float] | None,
    ) -> float | None:
        """计算余弦相似度，并把负值裁剪为 0 以便参与混合排序。"""
        if chunk_embedding is None or query_embedding is None:
            return None
        self._validate_vector(chunk_embedding)
        numerator = sum(
            left * right for left, right in zip(chunk_embedding, query_embedding, strict=True)
        )
        chunk_norm = sqrt(sum(value * value for value in chunk_embedding))
        query_norm = sqrt(sum(value * value for value in query_embedding))
        if chunk_norm == 0 or query_norm == 0:
            return 0.0
        return max(numerator / (chunk_norm * query_norm), 0.0)

    def _hybrid_score(self, lexical_score: int, vector_score: float | None) -> float:
        """合并词法与向量分数。

        词法分数使用 `score / (score + 2)` 压缩到 0-1 区间，避免长文本命中次数过多时
        完全淹没向量信号；没有向量时则保持原有词法降级路径。
        """
        if vector_score is None:
            return float(lexical_score)
        lexical_component = lexical_score / (lexical_score + 2) if lexical_score > 0 else 0.0
        return lexical_component * 0.45 + vector_score * 0.55


def serialize_retrieved_chunk(
    result: RetrievedChunk,
) -> dict[str, str | float | int | list[str] | None]:
    """把检索结果转换为 API 与聊天模块都可直接使用的结构。"""
    return {
        "document_id": str(result.document.id),
        "chunk_id": str(result.chunk.id),
        "document_title": result.document.title,
        "snippet": result.snippet,
        "page_number": result.chunk.page_number,
        "section_path": list(result.chunk.section_path),
        "start_offset": result.chunk.start_offset,
        "end_offset": result.chunk.end_offset,
        "score": result.score,
    }


def serialize_document_metadata(document: Document) -> dict[str, object]:
    """把文档模型转换为资料库 API 响应。"""
    return {
        "id": str(document.id),
        "filename": document.filename,
        "title": document.title,
        "source_type": document.source_type,
        "mime_type": document.mime_type,
        "classification": document.classification,
        "owner_user_id": document.owner_user_id,
        "allowed_user_ids": list(document.allowed_user_ids),
        "allowed_group_ids": list(document.allowed_group_ids),
        "page_count": document.page_count,
        "chunk_count": len(document.chunks),
        "storage_mode": "extracted_text_only",
        "allow_external_llm": document.allow_external_llm,
        "created_at": document.created_at.isoformat(),
        "updated_at": document.updated_at.isoformat(),
    }
