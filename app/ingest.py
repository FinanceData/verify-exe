"""S1 파싱·청킹 — MD/TXT/PDF 에서 문단·표·목록 블록을 뽑고 목차 경로를 유지한다."""
from __future__ import annotations

import re
from pathlib import Path

from .models import Block

PAGE_MARK = re.compile(r"<!--\s*page\s*:?\s*(\d+)\s*-->", re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


class IngestError(RuntimeError):
    pass


def ingest(path: str | Path) -> tuple[str, list[Block], int]:
    """(문서 제목, 블록 목록, 쪽수)를 돌려준다."""
    path = Path(path)
    if not path.exists():
        raise IngestError(f"파일이 없습니다: {path}")
    suffix = path.suffix.lower()
    if suffix in (".md", ".markdown", ".txt"):
        return _ingest_markdown(path.read_text(encoding="utf-8"), path.stem)
    if suffix == ".pdf":
        return _ingest_pdf(path)
    raise IngestError(f"지원하지 않는 형식: {suffix} (MD·TXT·PDF 만 지원, HWPX·DOCX 는 로드맵)")


def _ingest_markdown(text: str, fallback_title: str) -> tuple[str, list[Block], int]:
    if not text.strip():
        raise IngestError("텍스트가 비어 있습니다.")
    blocks: list[Block] = []
    headings: list[str] = []
    title = ""
    page, pages = 1, 1
    buf: list[str] = []
    buf_type = "text"

    def flush() -> None:
        nonlocal buf, buf_type
        body = "\n".join(buf).strip()
        if body:
            blocks.append(Block(block_id=f"B{len(blocks) + 1:03d}", page=page,
                                heading_path=" > ".join(headings) or "(머리말)",
                                type=buf_type, text=body))
        buf, buf_type = [], "text"

    for line in text.splitlines():
        m = PAGE_MARK.search(line)
        if m:
            flush()
            page = int(m.group(1))
            pages = max(pages, page)
            continue
        h = HEADING.match(line)
        if h:
            flush()
            level, name = len(h.group(1)), h.group(2).strip()
            if level == 1 and not title:
                title = name
                continue
            headings[:] = headings[: max(0, level - 2)]
            headings.append(name)
            continue
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        kind = "table" if stripped.startswith("|") else "list" if re.match(r"^([-*+]|\d+\.)\s", stripped) else "text"
        if buf and kind != buf_type:
            flush()
        buf_type = kind
        buf.append(line.rstrip())
    flush()
    return title or fallback_title, blocks, pages


def _ingest_pdf(path: Path) -> tuple[str, list[Block], int]:
    import pymupdf  # PyMuPDF

    doc = pymupdf.open(path)
    blocks: list[Block] = []
    title = (doc.metadata or {}).get("title") or path.stem
    total_chars = 0
    for pno, page in enumerate(doc, start=1):
        table_rects = []
        try:
            for tab in page.find_tables().tables:
                rows = tab.extract()
                md = "\n".join("| " + " | ".join((c or "").replace("\n", " ") for c in row) + " |" for row in rows)
                table_rects.append(tab.bbox)
                blocks.append(Block(block_id=f"B{len(blocks) + 1:03d}", page=pno,
                                    heading_path=f"p.{pno}", type="table", text=md))
                total_chars += len(md)
        except Exception:  # 표 탐지는 실패해도 본문 추출은 계속
            pass
        for x0, y0, x1, y1, txt, *_ in page.get_text("blocks"):
            if any(x0 >= r[0] - 1 and y0 >= r[1] - 1 and x1 <= r[2] + 1 and y1 <= r[3] + 1 for r in table_rects):
                continue
            txt = re.sub(r"[ \t]+", " ", txt).strip()
            if len(txt) < 2:
                continue
            total_chars += len(txt)
            blocks.append(Block(block_id=f"B{len(blocks) + 1:03d}", page=pno,
                                heading_path=f"p.{pno}", type="text", text=txt))
    if total_chars == 0:
        raise IngestError("OCR 미지원, 텍스트 PDF를 사용하세요")
    return title, blocks, len(doc)
