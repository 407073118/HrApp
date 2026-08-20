"""聊天模块路由。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.rate_limit import RateLimiter, get_chat_rate_limiter
from app.db.session import get_db_session
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.access import build_access_context
from app.modules.chat.dependencies import get_chat_settings
from app.modules.chat.providers import ChatProvider, get_chat_provider
from app.modules.chat.schemas import (
    CreateSessionRequest,
    MessageResponse,
    SessionHistoryResponse,
    SessionResponse,
    StreamMessageRequest,
)
from app.modules.chat.service import ChatService
from app.modules.documents.dependencies import get_optional_embedding_provider
from app.modules.documents.embeddings import EmbeddingProvider
from app.modules.models.credentials import ModelCredentialCipher
from app.modules.models.service import ModelConfigService

chat_router = APIRouter(prefix="/chat", tags=["聊天"])
ChatUserDep = Annotated[
    AuthenticatedPrincipal,
    Depends(require_permissions("chat:use")),
]
ChatLimiterDep = Annotated[RateLimiter, Depends(get_chat_rate_limiter)]


@chat_router.post("/sessions", response_model=SessionResponse, summary="创建聊天会话")
async def create_session(
    payload: CreateSessionRequest,
    principal: ChatUserDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_chat_settings)],
) -> SessionResponse:
    """创建当前用户的聊天会话。"""
    service = ChatService(
        session,
        model_config_service=ModelConfigService(
            session,
            cipher=ModelCredentialCipher(settings),
        ),
    )
    chat_session = await service.create_session(
        title=payload.title,
        access=build_access_context(principal),
        model_config_id=payload.model_config_id,
    )
    return SessionResponse(
        id=str(chat_session.id),
        title=chat_session.title,
        user_id=chat_session.user_id,
        model_config_id=(
            str(chat_session.model_config_id) if chat_session.model_config_id else None
        ),
        model_name=(chat_session.model_config.name if chat_session.model_config else None),
    )


@chat_router.get(
    "/sessions/{session_id}",
    response_model=SessionHistoryResponse,
    summary="读取聊天历史",
)
async def get_session_history(
    session_id: UUID,
    principal: ChatUserDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SessionHistoryResponse:
    """返回会话消息与引用来源。"""
    service = ChatService(session)
    chat_session = await service.get_session_history(
        session_id=session_id,
        access=build_access_context(principal),
    )
    return SessionHistoryResponse(
        id=str(chat_session.id),
        title=chat_session.title,
        user_id=chat_session.user_id,
        model_config_id=(
            str(chat_session.model_config_id) if chat_session.model_config_id else None
        ),
        model_name=(chat_session.model_config.name if chat_session.model_config else None),
        messages=[
            MessageResponse.model_validate(
                {
                    "id": str(message.id),
                    "role": message.role,
                    "content": message.content,
                    "status": message.message_metadata.get("status", "complete"),
                    "citations": [
                        {
                            "id": str(citation.id),
                            "document_id": citation.document_id,
                            "chunk_id": citation.chunk_id,
                            "document_title": citation.document_title,
                            "snippet": citation.snippet,
                            "page_number": citation.page_number,
                            "section_path": list(citation.section_path),
                            "start_offset": citation.start_offset,
                            "end_offset": citation.end_offset,
                        }
                        for citation in message.citations
                    ],
                }
            )
            for message in chat_session.messages
        ],
    )


@chat_router.post(
    "/sessions/{session_id}/messages/stream",
    summary="发送消息并返回 SSE 流",
)
async def stream_message(
    session_id: UUID,
    payload: StreamMessageRequest,
    principal: ChatUserDep,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    provider: Annotated[ChatProvider | None, Depends(get_chat_provider)],
    embedding_provider: Annotated[
        EmbeddingProvider | None,
        Depends(get_optional_embedding_provider),
    ],
    chat_limiter: ChatLimiterDep,
    settings: Annotated[Settings, Depends(get_chat_settings)],
) -> StreamingResponse:
    """返回标准化 SSE 事件流。"""
    await chat_limiter.enforce(f"user:{principal.user_id}")
    service = ChatService(
        session,
        provider=provider,
        embedding_provider=embedding_provider,
        max_external_document_classification=settings.openai_max_document_classification,
        model_config_service=ModelConfigService(
            session,
            cipher=ModelCredentialCipher(settings),
        ),
    )
    stream = await service.stream_message(
        session_id=session_id,
        payload=payload,
        access=build_access_context(principal),
    )
    return StreamingResponse(stream, media_type="text/event-stream")
