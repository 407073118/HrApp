"""Embedding provider 与混合检索测试。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.chat.access import AccessContext, ClearanceLevel
from app.modules.documents.embeddings import (
    EmbeddingProvider,
    OpenAIEmbeddingProvider,
)
from app.modules.documents.models import EMBEDDING_DIMENSIONS
from app.modules.documents.service import DocumentService, RetrievalQuery


def make_vector(*values: float) -> list[float]:
    """生成固定维度向量，未提供的位置统一补零。"""
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for index, value in enumerate(values):
        vector[index] = value
    return vector


@dataclass
class FakeEmbeddingProvider(EmbeddingProvider):
    """测试用 embedding provider。"""

    name: str = "fake-embedding"
    dimensions: int = EMBEDDING_DIMENSIONS
    max_batch_size: int = 2
    query_vector: list[float] | None = None
    text_vectors: dict[str, list[float]] | None = None
    calls: list[list[str]] | None = None

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if self.calls is None:
            self.calls = []
        self.calls.append(list(texts))
        if len(texts) == 1 and self.query_vector is not None:
            return [self.query_vector]
        if self.text_vectors is not None:
            return [self.text_vectors[text] for text in texts]
        return [make_vector(float(index + 1), 0.0) for index, _ in enumerate(texts)]


class FakeOpenAIEmbeddingsClient:
    """只暴露 embeddings.create 的最小假客户端。"""

    def __init__(self, *, response: object | None = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.called = 0
        self.embeddings = self

    async def create(self, **_: object) -> object:
        self.called += 1
        if self.error is not None:
            raise self.error
        return self.response


class FakeEmbeddingResponse:
    """模拟 OpenAI embedding 返回。"""

    def __init__(self, embeddings: list[list[float]]) -> None:
        self.data = [type("EmbeddingItem", (), {"embedding": vector}) for vector in embeddings]


async def test_ingest_bytes_persists_embeddings_and_batches_requests(
    db_session: AsyncSession,
) -> None:
    """有 embedding provider 时，分块应保存向量并按批次调用 provider。"""
    provider = FakeEmbeddingProvider(max_batch_size=1)
    service = DocumentService(db_session, embedding_provider=provider)

    document = await service.ingest_bytes(
        filename="vector.html",
        content_type="text/html",
        payload="""
        <html><body><h1>新能源</h1><p>光伏逆变器出口改善，储能订单修复。</p></body></html>
        """.encode(),
        owner_user_id="owner-1",
        classification=ClearanceLevel.INTERNAL,
        chunk_size=10,
        chunk_overlap=2,
    )

    assert len(document.chunks) >= 2
    assert all(chunk.embedding is not None for chunk in document.chunks)
    assert provider.calls is not None
    assert all(len(batch) == 1 for batch in provider.calls)


async def test_hybrid_search_prefers_vector_match_and_falls_back_to_lexical(
    db_session: AsyncSession,
) -> None:
    """向量可用时应参与排序，向量不可用时应稳健降级到词法召回。"""
    ingest_provider = FakeEmbeddingProvider(
        text_vectors={
            "光伏逆变器出口改善": make_vector(1.0, 0.0),
            "煤炭现货价格承压": make_vector(0.0, 1.0),
        }
    )
    service = DocumentService(db_session, embedding_provider=ingest_provider)
    await service.ingest_bytes(
        filename="solar.html",
        content_type="text/html",
        payload="<html><body><p>光伏逆变器出口改善</p></body></html>".encode(),
        owner_user_id="owner-1",
        classification=ClearanceLevel.INTERNAL,
    )
    await service.ingest_bytes(
        filename="coal.html",
        content_type="text/html",
        payload="<html><body><p>煤炭现货价格承压</p></body></html>".encode(),
        owner_user_id="owner-1",
        classification=ClearanceLevel.INTERNAL,
    )

    hybrid_provider = FakeEmbeddingProvider(query_vector=make_vector(0.95, 0.05))
    hybrid_service = DocumentService(db_session, embedding_provider=hybrid_provider)
    hybrid_results = await hybrid_service.search_chunks(
        RetrievalQuery(query="新能源设备景气", top_k=1),
        access=AccessContext(
            user_id="analyst-1",
            clearance=ClearanceLevel.INTERNAL,
            group_ids=set(),
        ),
    )

    assert hybrid_results[0].document.filename == "solar.html"
    assert hybrid_results[0].vector_score is not None

    lexical_service = DocumentService(db_session)
    lexical_results = await lexical_service.search_chunks(
        RetrievalQuery(query="煤炭价格", top_k=1),
        access=AccessContext(
            user_id="analyst-1",
            clearance=ClearanceLevel.INTERNAL,
            group_ids=set(),
        ),
    )

    assert lexical_results[0].document.filename == "coal.html"
    assert lexical_results[0].vector_score is None


async def test_openai_embedding_provider_rejects_missing_key_without_calling_client() -> None:
    """未配置 API key 时不得尝试发起 embedding 请求。"""
    client = FakeOpenAIEmbeddingsClient(
        response=FakeEmbeddingResponse([make_vector(1.0, 0.0)]),
    )
    provider = OpenAIEmbeddingProvider(
        Settings(
            environment="test",
            database_url="sqlite+aiosqlite:///./test.db",
            secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        ),
        client=client,
    )

    with pytest.raises(AppError) as error:
        await provider.embed_texts(["新能源"])

    assert error.value.code == "EMBEDDING_NOT_CONFIGURED"
    assert client.called == 0


async def test_openai_embedding_provider_reports_batch_limit() -> None:
    """超出 provider 批量上限时，应返回稳定领域错误。"""
    settings = Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///./test.db",
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        openai_api_key="sk-test",
    )
    provider = OpenAIEmbeddingProvider(
        settings,
        client=FakeOpenAIEmbeddingsClient(),
        max_batch_size=1,
    )

    with pytest.raises(AppError) as error:
        await provider.embed_texts(["a", "b"])

    assert error.value.code == "EMBEDDING_BATCH_TOO_LARGE"


async def test_openai_embedding_provider_reports_dimension_mismatch_and_upstream_error() -> None:
    """维度不匹配和上游异常都应转成稳定领域错误。"""
    settings = Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///./test.db",
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        openai_api_key="sk-test",
    )
    mismatch_provider = OpenAIEmbeddingProvider(
        settings,
        client=FakeOpenAIEmbeddingsClient(response=FakeEmbeddingResponse([[0.1, 0.2]])),
    )
    upstream_provider = OpenAIEmbeddingProvider(
        settings,
        client=FakeOpenAIEmbeddingsClient(error=RuntimeError("boom")),
    )

    with pytest.raises(AppError) as mismatch_error:
        await mismatch_provider.embed_texts(["新能源"])
    with pytest.raises(AppError) as upstream_error:
        await upstream_provider.embed_texts(["新能源"])

    assert mismatch_error.value.code == "EMBEDDING_DIMENSION_MISMATCH"
    assert upstream_error.value.code == "EMBEDDING_PROVIDER_ERROR"
