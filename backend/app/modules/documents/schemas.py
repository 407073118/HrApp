"""文档检索接口模式。"""

from pydantic import BaseModel, Field


class DocumentSearchRequest(BaseModel):
    """文档检索请求。"""

    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class DocumentSearchResult(BaseModel):
    """文档检索返回结果。"""

    document_id: str
    chunk_id: str
    document_title: str
    snippet: str
    page_number: int | None
    section_path: list[str]
    start_offset: int
    end_offset: int
    score: float


class DocumentSummaryResponse(BaseModel):
    """文档列表项与上传返回通用结构。"""

    id: str
    filename: str
    title: str
    source_type: str
    mime_type: str
    classification: int
    owner_user_id: str | None
    allowed_user_ids: list[str]
    allowed_group_ids: list[str]
    page_count: int
    chunk_count: int
    storage_mode: str
    allow_external_llm: bool
    created_at: str
    updated_at: str


class DocumentDetailResponse(DocumentSummaryResponse):
    """单篇文档详情响应。"""

    text_content: str
    extraction_metadata: dict[str, int]


class DocumentListResponse(BaseModel):
    """分页文档列表响应。"""

    page: int
    page_size: int
    total: int
    items: list[DocumentSummaryResponse]
