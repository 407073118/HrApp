"""确定性分块逻辑。"""

from __future__ import annotations

from dataclasses import dataclass

from app.modules.documents.parser import ParsedDocument


@dataclass(slots=True)
class ChunkDraft:
    """尚未落库的文档分块。"""

    sequence: int
    content: str
    page_number: int | None
    section_path: list[str]
    start_offset: int
    end_offset: int


def split_document(
    parsed: ParsedDocument,
    *,
    max_chars: int = 1200,
    overlap_chars: int = 120,
) -> list[ChunkDraft]:
    """按稳定窗口切分文档，并保留页码、章节与绝对偏移。"""
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars must be in [0, max_chars)")

    drafts: list[ChunkDraft] = []
    sequence = 0
    absolute_offset = 0
    for segment in parsed.segments:
        segment_text = segment.text.strip()
        if not segment_text:
            absolute_offset += 1
            continue

        local_start = 0
        while local_start < len(segment_text):
            local_end = min(len(segment_text), local_start + max_chars)
            if local_end < len(segment_text):
                boundary = segment_text.rfind(" ", local_start, local_end)
                if boundary >= local_start + max_chars // 2:
                    local_end = boundary

            raw_slice = segment_text[local_start:local_end]
            stripped_left = len(raw_slice) - len(raw_slice.lstrip())
            stripped_right = len(raw_slice.rstrip())
            adjusted_start = local_start + stripped_left
            adjusted_end = local_start + stripped_right
            chunk_text = segment_text[adjusted_start:adjusted_end]
            if not chunk_text:
                break

            drafts.append(
                ChunkDraft(
                    sequence=sequence,
                    content=chunk_text,
                    page_number=segment.page_number,
                    section_path=list(segment.section_path),
                    start_offset=absolute_offset + adjusted_start,
                    end_offset=absolute_offset + adjusted_end,
                )
            )
            sequence += 1

            if adjusted_end >= len(segment_text):
                break

            next_start = max(adjusted_end - overlap_chars, 0)
            if next_start <= local_start:
                next_start = adjusted_end
            local_start = next_start

        absolute_offset += len(segment_text) + 1

    return drafts
