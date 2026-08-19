"""HTML/PDF 文本解析。"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.core.errors import AppError


def normalize_text(value: str) -> str:
    """把连续空白压缩为单空格，保证偏移量与分块规则稳定。"""
    return " ".join(value.split())


@dataclass(slots=True)
class ParsedSegment:
    """解析后的连续文本段。"""

    text: str
    page_number: int | None
    section_path: list[str]


@dataclass(slots=True)
class ParsedDocument:
    """统一的解析结果。"""

    filename: str
    title: str | None
    source_type: str
    mime_type: str
    page_count: int
    full_text: str
    segments: list[ParsedSegment]
    metadata: dict[str, int]


class DocumentParser:
    """带安全约束的文档解析器。"""

    def __init__(
        self,
        *,
        max_bytes: int = 25 * 1024 * 1024,
        max_pdf_pages: int = 300,
        max_text_chars: int = 5_000_000,
    ) -> None:
        self.max_bytes = max_bytes
        self.max_pdf_pages = max_pdf_pages
        self.max_text_chars = max_text_chars

    def parse(self, *, filename: str, content_type: str, payload: bytes) -> ParsedDocument:
        """根据 MIME 类型与扩展名选择安全解析器。"""
        if not payload:
            raise AppError(code="EMPTY_DOCUMENT", message="文档内容为空", status_code=400)
        if len(payload) > self.max_bytes:
            raise AppError(code="DOCUMENT_TOO_LARGE", message="文档大小超过限制", status_code=413)

        suffix = Path(filename).suffix.lower()
        if content_type == "application/pdf" or suffix == ".pdf":
            try:
                return self._parse_pdf(filename=filename, payload=payload)
            except PyPdfError as error:
                raise AppError(
                    code="INVALID_DOCUMENT_CONTENT",
                    message="PDF文件损坏或格式不合法",
                    status_code=400,
                ) from error
        if content_type in {"text/html", "application/xhtml+xml"} or suffix in {".html", ".htm"}:
            return self._parse_html(filename=filename, payload=payload, mime_type=content_type)

        raise AppError(code="UNSUPPORTED_DOCUMENT", message="仅支持HTML和PDF文档", status_code=415)

    def _parse_html(self, *, filename: str, payload: bytes, mime_type: str) -> ParsedDocument:
        """解析 HTML，并移除脚本与样式等不可信节点。"""
        soup = BeautifulSoup(payload, "html.parser")
        for tag in soup(["script", "style", "noscript", "iframe"]):
            tag.decompose()

        headings: dict[int, str] = {}
        segments: list[ParsedSegment] = []
        for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li"]):
            text = normalize_text(tag.get_text(" ", strip=True))
            if not text:
                continue
            if tag.name and tag.name.startswith("h"):
                level = int(tag.name[1])
                headings = {key: value for key, value in headings.items() if key < level}
                headings[level] = text
                continue
            section_path = [value for _, value in sorted(headings.items())]
            segments.append(
                ParsedSegment(
                    text=text,
                    page_number=None,
                    section_path=section_path,
                )
            )

        if not segments:
            fallback = normalize_text(soup.get_text(" ", strip=True))
            if not fallback:
                raise AppError(
                    code="EMPTY_DOCUMENT",
                    message="HTML 文档未提取到有效文本",
                    status_code=400,
                )
            segments = [ParsedSegment(text=fallback, page_number=None, section_path=[])]

        full_text = "\n".join(segment.text for segment in segments)
        self._ensure_text_size(full_text)
        title_text = normalize_text(soup.title.get_text(" ", strip=True)) if soup.title else None
        return ParsedDocument(
            filename=filename,
            title=title_text or None,
            source_type="html",
            mime_type=mime_type or "text/html",
            page_count=1,
            full_text=full_text,
            segments=segments,
            metadata={"segment_count": len(segments)},
        )

    def _parse_pdf(self, *, filename: str, payload: bytes) -> ParsedDocument:
        """解析 PDF，并拒绝超大页数或加密文档。"""
        reader = PdfReader(BytesIO(payload))
        if reader.is_encrypted:
            raise AppError(code="UNSUPPORTED_DOCUMENT", message="暂不支持加密 PDF", status_code=415)
        if len(reader.pages) > self.max_pdf_pages:
            raise AppError(code="DOCUMENT_TOO_LARGE", message="PDF 页数超过限制", status_code=413)

        segments: list[ParsedSegment] = []
        for index, page in enumerate(reader.pages, start=1):
            text = normalize_text(page.extract_text() or "")
            if text:
                segments.append(
                    ParsedSegment(
                        text=text,
                        page_number=index,
                        section_path=[],
                    )
                )

        if not segments:
            raise AppError(code="EMPTY_DOCUMENT", message="PDF 未提取到有效文本", status_code=400)

        full_text = "\n".join(segment.text for segment in segments)
        self._ensure_text_size(full_text)

        return ParsedDocument(
            filename=filename,
            title=None,
            source_type="pdf",
            mime_type="application/pdf",
            page_count=len(reader.pages),
            full_text=full_text,
            segments=segments,
            metadata={"segment_count": len(segments)},
        )

    def _ensure_text_size(self, text: str) -> None:
        """限制解压后文本体积，防止小体积PDF解压成超大内容。"""
        if len(text) > self.max_text_chars:
            raise AppError(
                code="DOCUMENT_TOO_LARGE",
                message="文档解析后文本超过上限",
                status_code=413,
                details={"max_text_chars": self.max_text_chars},
            )
