"""Embedding provider 协议与 OpenAI 实现。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from openai import AsyncOpenAI

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.documents.models import EMBEDDING_DIMENSIONS


class EmbeddingProvider(ABC):
    """文档向量化 provider 协议。"""

    name: str
    dimensions: int
    max_batch_size: int

    @abstractmethod
    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """把文本批量编码为向量。"""


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """基于 OpenAI Embeddings API 的 provider。"""

    name = "openai-embedding"

    def __init__(
        self,
        settings: Settings,
        *,
        client: AsyncOpenAI | Any | None = None,
        dimensions: int = EMBEDDING_DIMENSIONS,
        max_batch_size: int = 32,
    ) -> None:
        self.settings = settings
        self._client = client
        self.dimensions = dimensions
        self.max_batch_size = max_batch_size

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """调用 OpenAI 生成向量，并把异常收敛为稳定领域错误。"""
        if not texts:
            return []

        api_key = (
            self.settings.openai_api_key.get_secret_value()
            if self.settings.openai_api_key is not None
            else None
        )
        if not api_key:
            raise AppError(
                code="EMBEDDING_NOT_CONFIGURED",
                message="OpenAI Embedding API Key 未配置，无法生成向量",
                status_code=503,
            )
        if len(texts) > self.max_batch_size:
            raise AppError(
                code="EMBEDDING_BATCH_TOO_LARGE",
                message="单次向量化文本数量超过上限",
                status_code=400,
                details={
                    "max_batch_size": self.max_batch_size,
                    "requested_batch_size": len(texts),
                },
            )

        client = self._client or AsyncOpenAI(api_key=api_key)
        try:
            response = await client.embeddings.create(
                model=self.settings.openai_embedding_model,
                input=list(texts),
                dimensions=self.dimensions,
                encoding_format="float",
            )
        except AppError:
            raise
        except Exception as error:
            raise AppError(
                code="EMBEDDING_PROVIDER_ERROR",
                message="向量服务调用失败",
                status_code=502,
                details={"provider": self.name, "reason": str(error)},
            ) from error

        vectors = [list(item.embedding) for item in response.data]
        if len(vectors) != len(texts):
            raise AppError(
                code="EMBEDDING_PROVIDER_ERROR",
                message="向量服务返回数量与请求不一致",
                status_code=502,
                details={"expected": len(texts), "actual": len(vectors)},
            )
        for vector in vectors:
            if len(vector) != self.dimensions:
                raise AppError(
                    code="EMBEDDING_DIMENSION_MISMATCH",
                    message="向量维度与系统配置不一致",
                    status_code=502,
                    details={"expected": self.dimensions, "actual": len(vector)},
                )
        return vectors
