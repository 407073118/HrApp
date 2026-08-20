"""聊天接口模式。"""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateSessionRequest(BaseModel):
    """创建聊天会话请求。"""

    title: str = Field(min_length=1, max_length=255)
    model_config_id: UUID | None = None


class StreamMessageRequest(BaseModel):
    """流式消息请求。"""

    content: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)


class CitationResponse(BaseModel):
    """消息引用响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_id: str
    document_title: str
    snippet: str
    page_number: int | None
    section_path: list[str]
    start_offset: int
    end_offset: int


class MessageResponse(BaseModel):
    """聊天消息响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    status: str = "complete"
    citations: list[CitationResponse] = Field(default_factory=list)


class SessionResponse(BaseModel):
    """聊天会话响应。"""

    id: str
    title: str
    user_id: str
    model_config_id: str | None = None
    model_name: str | None = None


class SessionHistoryResponse(SessionResponse):
    """带消息历史的会话响应。"""

    messages: list[MessageResponse]
