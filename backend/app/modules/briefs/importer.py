"""把本地生成的 HTML 日报转换为移动端可直接渲染的结构化内容。"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup, Tag

from app.core.errors import AppError
from app.modules.briefs.schemas import BriefPayload, BriefPayloadSection, BriefPayloadSource

_DATE_PATTERN = re.compile(r"(?<!\d)(20\d{2})[-_./年](\d{1,2})[-_./月](\d{1,2})(?:日)?(?!\d)")
_REMOVED_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "template")
_SECTION_HEADINGS = ("h2", "h3")
_ALL_HEADINGS = ("h1", "h2", "h3")


@dataclass(frozen=True, slots=True)
class ParsedBriefImport:
    """从 HTML 解析出的发布命令数据。"""

    title: str
    brief_date: date
    summary: str
    payload: BriefPayload


def parse_brief_html(
    content: bytes,
    *,
    filename: str,
    title_override: str | None = None,
    date_override: date | None = None,
) -> ParsedBriefImport:
    """解析 HTML，保留适合手机快速阅读的标题、摘要和分区条目。"""
    text = _decode_html(content)
    soup = BeautifulSoup(text, "html.parser")
    for tag in soup.find_all(_REMOVED_TAGS):
        tag.decompose()

    title = _resolve_title(soup, filename=filename, override=title_override)
    brief_date = date_override or _resolve_date(filename, title, soup.get_text(" ", strip=True))
    sections = _extract_sections(soup)
    if not sections:
        raise AppError(
            code="BRIEF_IMPORT_EMPTY",
            message="HTML 中没有可发布的日报正文",
            status_code=422,
        )

    flattened_items = [item for section in sections for item in section.items]
    summary = _resolve_summary(soup) or flattened_items[0]
    payload = BriefPayload(
        summary=summary,
        highlights=flattened_items[:3],
        sections=sections,
        source=BriefPayloadSource(
            filename=Path(filename).name,
            sha256=hashlib.sha256(content).hexdigest(),
        ),
    )
    return ParsedBriefImport(
        title=title,
        brief_date=brief_date,
        summary=summary,
        payload=payload,
    )


def _decode_html(content: bytes) -> str:
    """优先读取现代 UTF-8，兼容本地历史脚本常见的 GB18030。"""
    if not content.strip():
        raise AppError(
            code="BRIEF_IMPORT_EMPTY",
            message="上传的日报文件为空",
            status_code=422,
        )
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise AppError(
        code="BRIEF_IMPORT_ENCODING_UNSUPPORTED",
        message="日报编码无法识别，请导出为 UTF-8 或 GB18030",
        status_code=422,
    )


def _resolve_title(soup: BeautifulSoup, *, filename: str, override: str | None) -> str:
    """按人工覆盖、HTML title、首个 H1、文件名的顺序确定标题。"""
    first_heading = soup.find("h1")
    candidates = [
        override,
        soup.title.get_text(" ", strip=True) if soup.title else None,
        _tag_text(first_heading if isinstance(first_heading, Tag) else None),
        Path(filename).stem,
    ]
    for candidate in candidates:
        normalized = _normalize_text(candidate or "")
        if normalized:
            return normalized[:200]
    raise AppError(
        code="BRIEF_IMPORT_TITLE_MISSING",
        message="无法识别日报标题",
        status_code=422,
    )


def _resolve_date(*candidates: str) -> date:
    """从文件名、标题或正文中识别交易日期。"""
    for candidate in candidates:
        match = _DATE_PATTERN.search(candidate)
        if match is None:
            continue
        try:
            return date(*(int(part) for part in match.groups()))
        except ValueError:
            continue
    raise AppError(
        code="BRIEF_IMPORT_DATE_MISSING",
        message="无法识别日报日期，请在上传时指定日期",
        status_code=422,
    )


def _resolve_summary(soup: BeautifulSoup) -> str | None:
    """优先使用 HTML 描述，否则使用首个有效段落。"""
    meta = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if isinstance(meta, Tag):
        content = meta.get("content")
        if isinstance(content, str) and _normalize_text(content):
            return _normalize_text(content)

    for paragraph in soup.find_all("p"):
        text = _tag_text(paragraph)
        if text:
            return text
    return None


def _extract_sections(soup: BeautifulSoup) -> list[BriefPayloadSection]:
    """按二三级标题切分正文；无标题文档统一落入“正文”。"""
    sections: list[BriefPayloadSection] = []
    for heading in soup.find_all(_SECTION_HEADINGS):
        if not isinstance(heading, Tag):
            continue
        name = _tag_text(heading)
        if not name:
            continue
        items: list[str] = []
        for sibling in heading.next_siblings:
            if isinstance(sibling, Tag) and sibling.name in _ALL_HEADINGS:
                break
            if isinstance(sibling, Tag):
                items.extend(_extract_items(sibling))
        items = _deduplicate(items)
        if items:
            sections.append(BriefPayloadSection(name=name[:80], items=items))

    if sections:
        return sections

    body = soup.body or soup
    fallback_items: list[str] = []
    for child in body.children:
        if not isinstance(child, Tag) or child.name in _ALL_HEADINGS:
            continue
        fallback_items.extend(_extract_items(child))
    fallback_items = _deduplicate(fallback_items)
    if not fallback_items:
        return []
    return [BriefPayloadSection(name="正文", items=fallback_items)]


def _extract_items(tag: Tag) -> list[str]:
    """从一个 HTML 块提取段落、列表项或表格行，避免重复读取容器文本。"""
    if tag.name == "p":
        return [_tag_text(tag)] if _tag_text(tag) else []
    if tag.name == "li":
        return [_tag_text(tag)] if _tag_text(tag) else []
    if tag.name == "tr":
        cells = [_tag_text(cell) for cell in tag.find_all(("th", "td"), recursive=False)]
        cells = [cell for cell in cells if cell]
        return ["｜".join(cells)] if cells else []

    blocks = tag.find_all(("p", "li", "tr"))
    if blocks:
        items: list[str] = []
        for block in blocks:
            if block.name == "p" and block.find_parent("li") is not None:
                continue
            if block.name in {"p", "li"} and block.find_parent("tr") is not None:
                continue
            items.extend(_extract_items(block))
        return items

    text = _tag_text(tag)
    return [text] if text else []


def _tag_text(tag: Tag | None) -> str:
    if tag is None:
        return ""
    return _normalize_text(tag.get_text(" ", strip=True))


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _deduplicate(items: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        normalized = _normalize_text(item)
        if normalized and normalized not in seen:
            result.append(normalized)
            seen.add(normalized)
    return result
