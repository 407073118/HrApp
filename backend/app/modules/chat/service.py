"""聊天会话与 SSE 编排服务。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

import orjson
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import AppError
from app.modules.audit.service import record_audit
from app.modules.chat.access import AccessContext
from app.modules.chat.models import ChatCitation, ChatMessage, ChatSession
from app.modules.chat.providers import ChatProvider, ChatProviderCitation, ChatProviderRequest
from app.modules.chat.schemas import StreamMessageRequest
from app.modules.documents.embeddings import EmbeddingProvider
from app.modules.documents.service import DocumentService, RetrievalQuery


class ChatService:
    """负责会话持久化、检索上下文与 SSE 事件编排。"""

    def __init__(
        self,
        session: AsyncSession,
        *,
        provider: ChatProvider | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        max_external_document_classification: int = 2,
    ) -> None:
        self.session = session
        self.provider = provider
        self.embedding_provider = embedding_provider
        self.max_external_document_classification = max_external_document_classification

    async def create_session(self, *, title: str, access: AccessContext) -> ChatSession:
        """创建当前用户的聊天会话。"""
        session = ChatSession(user_id=access.user_id, title=title.strip())
        self.session.add(session)
        await self.session.commit()
        await self.session.refresh(session)
        return session

    async def get_session_history(self, *, session_id: UUID, access: AccessContext) -> ChatSession:
        """按用户隔离读取会话历史。"""
        session = await self._get_owned_session(session_id=session_id, access=access)
        return session

    async def stream_message(
        self,
        *,
        session_id: UUID,
        payload: StreamMessageRequest,
        access: AccessContext,
    ) -> AsyncIterator[bytes]:
        """生成聊天流，并在完成后持久化助手回答与引用。"""
        session = await self._get_owned_session(session_id=session_id, access=access)
        provider = self.provider
        if provider is None:
            raise AppError(
                code="CHAT_PROVIDER_REQUIRED",
                message="未配置聊天 Provider",
                status_code=500,
            )
        user_message = ChatMessage(
            session_id=session.id,
            role="user",
            content=payload.content.strip(),
            provider_name=None,
            message_metadata={},
        )
        self.session.add(user_message)
        await self.session.commit()
        await self.session.refresh(user_message)

        document_service = DocumentService(
            self.session,
            embedding_provider=self.embedding_provider,
        )
        retrieved = await document_service.search_chunks(
            RetrievalQuery(query=payload.content, top_k=payload.top_k),
            access=access,
        )
        # 文档可见不等于可出境；必须同时满足文档开关和系统密级上限。
        retrieved = [
            result
            for result in retrieved
            if result.document.allow_external_llm
            and result.document.classification <= self.max_external_document_classification
        ]
        retrieval_citations = []
        for result in retrieved:
            retrieval_citations.append(
                ChatProviderCitation(
                    document_id=str(result.document.id),
                    chunk_id=str(result.chunk.id),
                    document_title=result.document.title,
                    snippet=result.snippet,
                    page_number=result.chunk.page_number,
                    section_path=list(result.chunk.section_path),
                    start_offset=result.chunk.start_offset,
                    end_offset=result.chunk.end_offset,
                )
            )
        request = ChatProviderRequest(
            session_id=str(session.id),
            user_id=access.user_id,
            prompt=payload.content.strip(),
            conversation=[
                {"role": message.role, "content": message.content} for message in session.messages
            ],
            citations=retrieval_citations,
            # 外部模型元数据仅保留会话号，不传送内部用户ID。
            metadata={"session_id": str(session.id)},
        )

        async def event_stream() -> AsyncIterator[bytes]:
            assistant_fragments: list[str] = []
            persisted_citations: dict[str, ChatProviderCitation] = {
                citation.chunk_id: citation for citation in retrieval_citations
            }
            try:
                yield encode_sse(
                    "meta",
                    {
                        "session_id": str(session.id),
                        "user_message_id": str(user_message.id),
                        "provider": provider.name,
                        "retrieval_count": len(retrieval_citations),
                    },
                )
                for citation in retrieval_citations:
                    yield encode_sse("citation", citation.to_event_payload())

                async for event in provider.stream_response(request):
                    if event.type == "meta" and event.meta:
                        yield encode_sse("meta", event.meta)
                        continue
                    if event.type == "delta" and event.delta:
                        assistant_fragments.append(event.delta)
                        yield encode_sse("delta", {"delta": event.delta})
                        continue
                    if event.type == "citation" and event.citation:
                        persisted_citations.setdefault(event.citation.chunk_id, event.citation)
                        yield encode_sse("citation", event.citation.to_event_payload())

                assistant_content = "".join(assistant_fragments).strip()
                assistant_message = ChatMessage(
                    session_id=session.id,
                    role="assistant",
                    content=assistant_content,
                    provider_name=provider.name,
                    message_metadata={
                        "retrieval_count": len(retrieval_citations),
                        "external_document_ids": sorted(
                            {citation.document_id for citation in retrieval_citations}
                        ),
                    },
                )
                self.session.add(assistant_message)
                await self.session.flush()
                for citation in persisted_citations.values():
                    self.session.add(
                        ChatCitation(
                            message_id=assistant_message.id,
                            document_id=citation.document_id,
                            chunk_id=citation.chunk_id,
                            document_title=citation.document_title,
                            snippet=citation.snippet,
                            page_number=citation.page_number,
                            section_path=list(citation.section_path),
                            start_offset=citation.start_offset,
                            end_offset=citation.end_offset,
                        )
                    )
                if retrieval_citations:
                    await record_audit(
                        self.session,
                        action="CHAT_EXTERNAL_CONTEXT_SENT",
                        resource_type="chat_session",
                        resource_id=str(session.id),
                        user_id=UUID(access.user_id),
                        status="success",
                        metadata={
                            "provider": provider.name,
                            "document_ids": sorted(
                                {citation.document_id for citation in retrieval_citations}
                            ),
                            "chunk_count": len(retrieval_citations),
                        },
                    )
                await self.session.commit()
                await self.session.refresh(assistant_message)
                yield encode_sse(
                    "done",
                    {
                        "message_id": str(assistant_message.id),
                        "content": assistant_content,
                        "citation_count": len(persisted_citations),
                    },
                )
            except AppError as error:
                await self.session.rollback()
                yield encode_sse(
                    "error",
                    {
                        "code": error.code,
                        "message": error.message,
                        "details": error.details,
                    },
                )
            except Exception:
                await self.session.rollback()
                yield encode_sse(
                    "error",
                    {
                        "code": "CHAT_STREAM_FAILED",
                        "message": "聊天流生成失败",
                    },
                )

        return event_stream()

    async def _get_owned_session(self, *, session_id: UUID, access: AccessContext) -> ChatSession:
        """只允许会话所有者访问历史与流式接口。"""
        statement = (
            select(ChatSession)
            .options(
                selectinload(ChatSession.messages).selectinload(ChatMessage.citations),
            )
            .where(ChatSession.id == session_id, ChatSession.user_id == access.user_id)
        )
        session = await self.session.scalar(statement)
        if session is None:
            raise AppError(code="CHAT_SESSION_NOT_FOUND", message="会话不存在", status_code=404)
        return session


def encode_sse(event: str, payload: dict[str, object]) -> bytes:
    """输出严格 JSON 编码的 SSE 帧。"""
    data = orjson.dumps(payload).decode("utf-8")
    return f"event: {event}\ndata: {data}\n\n".encode()
