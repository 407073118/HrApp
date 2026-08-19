"""文档模块依赖。"""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings
from app.modules.chat.dependencies import get_chat_settings
from app.modules.documents.embeddings import EmbeddingProvider, OpenAIEmbeddingProvider


def get_document_settings(
    settings: Annotated[Settings, Depends(get_chat_settings)],
) -> Settings:
    """文档模块配置依赖。

    单独暴露一层是为了让测试可以只覆盖文档上传大小等参数，
    同时不影响聊天模块对相同 Settings 实例的其他依赖。
    """
    return settings


def get_optional_embedding_provider(
    settings: Annotated[Settings, Depends(get_document_settings)],
) -> EmbeddingProvider | None:
    """返回可选 embedding provider。

    未配置 API key 时返回 `None`，这样文档检索和聊天检索都能自动退回词法路径，
    而不是把“无向量能力”误当成接口失败。
    """
    if settings.openai_api_key is None:
        return None
    return OpenAIEmbeddingProvider(settings)
