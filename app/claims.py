"""S2 검증 대상 Claim 추출·분류 — Liner Router(liner-gpt-router) + 결정론 URL 추출."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from .liner import LinerClient
from .models import Block, Claim

PROMPT_DIR = Path(__file__).parent / "prompts"
URL_RE = re.compile(r"https?://[^\s<>()\"'`|\]]+")
VALID_TYPES = {"LAW", "STAT", "PRODUCT", "TOOL_VERSION", "DATE"}
BATCH = 20

QUERY_TEMPLATES = {
    "LAW": '"{x}" 현행 개정 시행일',
    "STAT": "{x} 최신 발표",
    "TOOL_VERSION": "{x} 최신 버전",
    "PRODUCT": "{x} 현행 기준",
    "DATE": "{x} 시행일",
}


def _norm(s: str) -> str:
    return re.sub(r"[\s*_`\"'“”‘’]+", "", s)


def extract_urls(blocks: list[Block]) -> list[Claim]:
    out: list[Claim] = []
    for b in blocks:
        for url in URL_RE.findall(b.text):
            url = url.rstrip(".,;:)")
            out.append(Claim(claim_id="", block_id=b.block_id, heading_path=b.heading_path, page=b.page,
                             text=url, claim_type="URL", why="링크는 이전·삭제되기 쉬움",
                             search_query="", priority=2))
    return out


def extract_claims(client: LinerClient, blocks: list[Block], *, as_of: str,
                   max_claims: int = 40) -> tuple[list[Claim], Optional[str], list[dict]]:
    """(claims, 문서 기준일, 버려진 후보[사유 포함])."""
    system = (PROMPT_DIR / "extract.md").read_text(encoding="utf-8")
    by_id = {b.block_id: b for b in blocks}
    found: list[Claim] = []
    dropped: list[dict] = []
    doc_date: Optional[str] = None
    text_blocks = [b for b in blocks if b.text.strip()]

    for i in range(0, len(text_blocks), BATCH):
        chunk = text_blocks[i:i + BATCH]
        payload = [{"block_id": b.block_id, "heading_path": b.heading_path, "page": b.page, "text": b.text}
                   for b in chunk]
        user = (f"검수 기준일: {as_of}\n올해 연도: {as_of[:4]}\n\n블록 목록(JSON):\n"
                + json.dumps(payload, ensure_ascii=False))
        data = client.chat_json(system, user, purpose=f"claim 추출 {i // BATCH + 1}")
        doc_date = doc_date or data.get("doc_date") or None
        for c in data.get("claims", []):
            block = by_id.get(str(c.get("block_id", "")))
            text = str(c.get("text", "")).strip()
            ctype = str(c.get("claim_type", "")).upper()
            # 환각 방지: 블록 원문에 그대로 있는 문장만 인정
            if not block or not text or _norm(text) not in _norm(block.text):
                dropped.append({"text": text, "reason": "원문에 없는 문장(LLM 환각 의심)"})
                continue
            if ctype not in VALID_TYPES:
                dropped.append({"text": text, "reason": f"알 수 없는 유형 {ctype}"})
                continue
            query = str(c.get("search_query") or "").strip() or QUERY_TEMPLATES[ctype].format(x=text[:40])
            why = str(c.get("why", ""))
            if c.get("needs_scholar"):
                why = "[scholar] " + why
            kq = c.get("knowledge_query")
            found.append(Claim(claim_id="", block_id=block.block_id, heading_path=block.heading_path,
                               page=block.page, text=text, claim_type=ctype, why=why, search_query=query,
                               knowledge_query=str(kq).strip() if kq and ctype == "STAT" else None,
                               priority=min(3, max(1, int(c.get("priority", 2) or 2)))))

    found.extend(extract_urls(blocks))
    # 중복 제거 → 문서 순서 정렬 → 상한
    seen: set[str] = set()
    uniq: list[Claim] = []
    for c in sorted(found, key=lambda c: (c.block_id, c.claim_type == "URL")):
        key = _norm(c.text)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    if len(uniq) > max_claims:
        keep = sorted(uniq, key=lambda c: c.priority)[:max_claims]
        keep_ids = {id(c) for c in keep}
        for c in uniq:
            if id(c) not in keep_ids:
                dropped.append({"text": c.text, "reason": f"--max-claims {max_claims} 상한 초과(우선순위 {c.priority})"})
        uniq = [c for c in uniq if id(c) in keep_ids]
    for n, c in enumerate(uniq, start=1):
        c.claim_id = f"C-{n:02d}"
    return uniq, doc_date, dropped
