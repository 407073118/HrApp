"""文档解析、分块与检索测试。"""

from io import BytesIO

import pytest
from pypdf import PdfWriter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.chat.access import AccessContext, ClearanceLevel
from app.modules.documents.service import DocumentService, RetrievalQuery


async def test_html_ingestion_creates_deterministic_chunks(db_session: AsyncSession) -> None:
    """HTML 文档应去除危险标签并生成带章节与偏移量的稳定分块。"""
    service = DocumentService(db_session)

    document = await service.ingest_bytes(
        filename="strategy.html",
        content_type="text/html",
        payload="""
        <html>
          <head>
            <title>2026年度策略</title>
            <script>alert('xss')</script>
          </head>
          <body>
            <h1>新能源</h1>
            <p>新能源板块在2026年有望受益于竞价趋缓和出清提速。</p>
            <h2>光伏</h2>
            <p>组件环节估值与供需已开始再平衡，头部企业盈利能力修复明确。</p>
          </body>
        </html>
        """.encode(),
        owner_user_id="analyst-1",
        classification=ClearanceLevel.INTERNAL,
        allowed_group_ids=["research"],
        chunk_size=28,
        chunk_overlap=6,
    )

    assert document.title == "2026年度策略"
    assert len(document.chunks) >= 3
    assert all("alert" not in chunk.content for chunk in document.chunks)
    assert document.chunks[0].section_path == ["新能源"]
    assert document.chunks[1].start_offset < document.chunks[1].end_offset
    assert [chunk.sequence for chunk in document.chunks] == list(range(len(document.chunks)))


async def test_empty_pdf_is_rejected(db_session: AsyncSession) -> None:
    """空白 PDF 不得进入检索库。"""
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    payload = BytesIO()
    writer.write(payload)

    service = DocumentService(db_session)

    with pytest.raises(AppError) as error:
        await service.ingest_bytes(
            filename="blank.pdf",
            content_type="application/pdf",
            payload=payload.getvalue(),
            owner_user_id="analyst-1",
            classification=ClearanceLevel.INTERNAL,
        )

    assert error.value.code == "EMPTY_DOCUMENT"


async def test_malformed_pdf_returns_stable_domain_error(db_session: AsyncSession) -> None:
    """伪造PDF不得把解析器异常和服务器堆栈暴露给客户端。"""
    with pytest.raises(AppError) as error:
        await DocumentService(db_session).ingest_bytes(
            filename="broken.pdf",
            content_type="application/pdf",
            payload=b"%PDF-this-is-not-a-real-pdf",
            owner_user_id="analyst-1",
            classification=ClearanceLevel.INTERNAL,
        )

    assert error.value.code == "INVALID_DOCUMENT_CONTENT"


async def test_retrieval_respects_clearance_and_group_access(db_session: AsyncSession) -> None:
    """检索结果必须先经过密级和群组权限过滤。"""
    service = DocumentService(db_session)
    await service.ingest_bytes(
        filename="public.html",
        content_type="text/html",
        payload=b"<html><body><h1>\xe7\xa0\x94\xe6\x8a\xa5</h1><p>\xe6\x96\xb0\xe8\x83\xbd\xe6\xba\x90\xe9\x9c\x80\xe6\xb1\x82\xe5\x9b\x9e\xe6\x9a\x96</p></body></html>",
        owner_user_id="owner-1",
        classification=ClearanceLevel.INTERNAL,
        allowed_group_ids=["research"],
    )
    await service.ingest_bytes(
        filename="secret.html",
        content_type="text/html",
        payload=b"<html><body><h1>\xe5\x86\x85\xe5\x8f\x82</h1><p>\xe6\x96\xb0\xe8\x83\xbd\xe6\xba\x90\xe9\x9a\x90\xe5\x90\xab\xe7\x9b\xae\xe6\xa0\x87\xe4\xbb\xb7</p></body></html>",
        owner_user_id="owner-2",
        classification=ClearanceLevel.SECRET,
        allowed_group_ids=["strategy"],
    )

    results = await service.search_chunks(
        RetrievalQuery(query="新能源", top_k=10),
        access=AccessContext(
            user_id="analyst-1",
            clearance=ClearanceLevel.INTERNAL,
            group_ids={"research"},
        ),
    )

    assert len(results) == 1
    assert results[0].document.title == "public.html"
