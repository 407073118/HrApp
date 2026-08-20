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
from app.modules.chat.providers import (
    ChatProvider,
    ChatProviderCitation,
    ChatProviderRequest,
    OpenAICompatibleChatProvider,
)
from app.modules.chat.schemas import StreamMessageRequest
from app.modules.documents.embeddings import EmbeddingProvider
from app.modules.documents.service import DocumentService, RetrievalQuery
from app.modules.models.service import ModelConfigService


class ChatService:
    """负责会话持久化、检索上下文与 SSE 事件编排。"""

    def __init__(
        self,
        session: AsyncSession,
        *,
        provider: ChatProvider | None = None,
        embedding_provider: EmbeddingProvider | None = None,
        max_external_document_classification: int = 2,
        model_config_service: ModelConfigService | None = None,
    ) -> None:
        self.session = session
        self.provider = provider
        self.embedding_provider = embedding_provider
        self.max_external_document_classification = max_external_document_classification
        self.model_config_service = model_config_service

    async def create_session(
        self,
        *,
        title: str,
        access: AccessContext,
        model_config_id: UUID | None = None,
    ) -> ChatSession:
        """创建当前用户的聊天会话。"""
        selected_model = (
            await self.model_config_service.resolve_for_session(model_config_id)
            if self.model_config_service is not None
            else None
        )
        session = ChatSession(
            user_id=access.user_id,
            title=title.strip(),
            model_config_id=selected_model.id if selected_model is not None else None,
        )
        self.session.add(session)
        await self.session.commit()
        await self.session.refresh(session)
        await self.session.refresh(session, attribute_names=["model_config"])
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
        provider = await self._resolve_provider(session)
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
        model_classification_limit = (
            session.model_config.max_document_classification
            if session.model_config is not None
            else self.max_external_document_classification
        )
        external_classification_limit = min(
            self.max_external_document_classification,
            model_classification_limit,
        )
        retrieved = [
            result
            for result in retrieved
            if result.document.allow_external_llm
            and result.document.classification <= external_classification_limit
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
            chat_session_id = session.id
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
                assistant_message = await self._persist_assistant_message(
                    chat_session_id=chat_session_id,
                    provider=provider,
                    content=assistant_content,
                    status="complete",
                    error_code=None,
                    retrieval_citations=retrieval_citations,
                    persisted_citations=persisted_citations,
                    access=access,
                )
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
                partial_message_id = await self._persist_incomplete_message_safely(
                    chat_session_id=chat_session_id,
                    provider=provider,
                    fragments=assistant_fragments,
                    error_code=error.code,
                    retrieval_citations=retrieval_citations,
                    persisted_citations=persisted_citations,
                    access=access,
                )
                yield encode_sse(
                    "error",
                    {
                        "code": error.code,
                        "message": error.message,
                        "details": error.details,
                        "partial_message_id": partial_message_id,
                    },
                )
            except Exception:
                await self.session.rollback()
                partial_message_id = await self._persist_incomplete_message_safely(
                    chat_session_id=chat_session_id,
                    provider=provider,
                    fragments=assistant_fragments,
                    error_code="CHAT_STREAM_FAILED",
                    retrieval_citations=retrieval_citations,
                    persisted_citations=persisted_citations,
                    access=access,
                )
                yield encode_sse(
                    "error",
                    {
                        "code": "CHAT_STREAM_FAILED",
                        "message": "聊天流生成失败",
                        "partial_message_id": partial_message_id,
                    },
                )

        return event_stream()

    async def _resolve_provider(self, session: ChatSession) -> ChatProvider:
        """优先使用会话绑定模型，无数据库配置时才走旧 Provider 兜底。"""
        if session.model_config is None and self.model_config_service is not None:
            # 迁移前的会话没有外键；首次继续聊天时固定当前默认模型。
            selected_model = await self.model_config_service.resolve_for_session(None)
            if selected_model is not None:
                session.model_config_id = selected_model.id
                session.model_config = selected_model
                await self.session.flush()
        if session.model_config is not None and self.model_config_service is not None:
            if not session.model_config.is_enabled:
                raise AppError(
                    code="MODEL_CONFIG_DISABLED",
                    message="当前会话绑定的模型已停用",
                    status_code=409,
                )
            if session.model_config.execution_mode != "direct":
                raise AppError(
                    code="MODEL_EXECUTION_MODE_UNSUPPORTED",
                    message="当前版本尚未启用 Agent/Harness 执行模式",
                    status_code=409,
                )
            if not session.model_config.supports_streaming:
                raise AppError(
                    code="MODEL_STREAMING_UNSUPPORTED",
                    message="当前模型不支持手机端所需的流式输出",
                    status_code=409,
                )
            api_key = await self.model_config_service.decrypt_api_key(session.model_config)
            return OpenAICompatibleChatProvider(
                base_url=session.model_config.base_url,
                api_key=api_key,
                model_id=session.model_config.model_id,
                supports_thinking=session.model_config.supports_thinking,
            )
        if self.provider is not None:
            return self.provider
        raise AppError(
            code="OPENAI_NOT_CONFIGURED",
            message="尚未配置可用的聊天模型",
            status_code=503,
        )

    async def _persist_assistant_message(
        self,
        *,
        chat_session_id: UUID,
        provider: ChatProvider,
        content: str,
        status: str,
        error_code: str | None,
        retrieval_citations: list[ChatProviderCitation],
        persisted_citations: dict[str, ChatProviderCitation],
        access: AccessContext,
    ) -> ChatMessage:
        """持久化完整或中断的助手回答，并保留同一份引用与审计证据。"""
        metadata: dict[str, object] = {
            "status": status,
            "retrieval_count": len(retrieval_citations),
            "external_document_ids": sorted(
                {citation.document_id for citation in retrieval_citations}
            ),
        }
        if error_code is not None:
            metadata["error_code"] = error_code
        assistant_message = ChatMessage(
            session_id=chat_session_id,
            role="assistant",
            content=content,
            provider_name=provider.name,
            message_metadata=metadata,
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
                resource_id=str(chat_session_id),
                user_id=UUID(access.user_id),
                status="success" if status == "complete" else "failure",
                metadata={
                    "provider": provider.name,
                    "document_ids": sorted(
                        {citation.document_id for citation in retrieval_citations}
                    ),
                    "chunk_count": len(retrieval_citations),
                    "response_status": status,
                },
            )
        await self.session.commit()
        await self.session.refresh(assistant_message)
        return assistant_message

    async def _persist_incomplete_message_safely(
        self,
        *,
        chat_session_id: UUID,
        provider: ChatProvider,
        fragments: list[str],
        error_code: str,
        retrieval_citations: list[ChatProviderCitation],
        persisted_citations: dict[str, ChatProviderCitation],
        access: AccessContext,
    ) -> str | None:
        """尽力保留已经发给客户端的部分文本，不让二次落库错误吞掉原错误。"""
        content = "".join(fragments).strip()
        if not content:
            return None
        try:
            message = await self._persist_assistant_message(
                chat_session_id=chat_session_id,
                provider=provider,
                content=content,
                status="incomplete",
                error_code=error_code,
                retrieval_citations=retrieval_citations,
                persisted_citations=persisted_citations,
                access=access,
            )
            return str(message.id)
        except Exception:
            await self.session.rollback()
            return None

    async def _get_owned_session(self, *, session_id: UUID, access: AccessContext) -> ChatSession:
        """只允许会话所有者访问历史与流式接口。"""
        statement = (
            select(ChatSession)
            .options(
                selectinload(ChatSession.messages).selectinload(ChatMessage.citations),
                selectinload(ChatSession.model_config),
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
