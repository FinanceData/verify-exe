"""S3 교차 검증·판정 — 결정론 규칙 → Liner Search 근거 수집 → Router 판정 → 결정표로 최종 확정."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Callable, Optional

from . import rules
from .liner import LinerClient, LinerError
from .models import Claim, ClaimResult, Evidence

PROMPT_DIR = Path(__file__).parent / "prompts"
# Premium Data 표의 원천 기관 → 등급 A (그 밖의 데이터 벤더는 B)
OFFICIAL_DATA = ("bank for international settlements", "bis", "imf", "international monetary fund", "oecd",
                 "world bank", "bank of korea", "한국은행", "federal reserve", "statistics korea", "통계청",
                 "kosis", "ecb", "european central bank")


def wants_knowledge(claim: Claim, allow: bool) -> bool:
    """시장·거시 수치(금리·환율·주가·지수)만 Premium Data 표를 부른다. 나머지 검색은 전부 $1 단가.

    실측(2026-11-24): knowledge 표는 한국어 긴 검색어에는 거의 붙지 않고, 짧은 영어 구문
    ('South Korea central bank policy rate')에 붙는다 → 추출 단계에서 knowledge_query 를 따로 만든다.
    """
    return allow and claim.claim_type == "STAT" and bool(claim.knowledge_query)


def collect_evidence(client: LinerClient, claim: Claim, *, lang: str, max_results: int,
                     allow_knowledge: bool, allow_scholar: bool) -> list[Evidence]:
    ev: list[Evidence] = []

    def add_results(results: list[dict], source: str) -> None:
        for r in results:
            url = r.get("url") or ""
            ev.append(Evidence(
                evidence_id=f"E{len(ev) + 1}", grade=rules.grade_for(url, source), source=source,
                title=(r.get("title") or "")[:200], url=url,
                hostname=r.get("hostname") or rules.hostname_of(url),
                # date 가 null 이면 그대로 None — published_date 로 승격하지 않는다(원칙 3).
                published_date=r.get("date") or None,
                snippet=(r.get("description") or "")[:600]))

    if allow_scholar and claim.why.startswith("[scholar]"):
        data = client.search_scholar(claim.search_query, lang=lang, max_results=5)
        add_results(data.get("results", []), "scholar")

    # 웹 근거는 항상 include_knowledge=false ($1 / 1,000건).
    # 법령·제품 정보는 date_range 를 걸지 않는다(오래된 기준 문서가 잘려 나가는 것 방지).
    data = client.search_web(claim.search_query, lang=lang, max_results=max_results, include_knowledge=False)
    add_results(data.get("results", []), "web")

    if wants_knowledge(claim, allow_knowledge):
        kdata = client.search_web(claim.knowledge_query, lang=None, max_results=1, include_knowledge=True)
        for k in kdata.get("knowledge") or []:
            ev.append(knowledge_evidence(k, f"E{len(ev) + 1}"))
    return ev


def knowledge_evidence(k: dict, evidence_id: str) -> Evidence:
    """Premium Data 표(columns/rows)를 근거 1건으로. 첫 데이터 열(질의 대상)만 남기고 최근 30행."""
    cols = [str(c) for c in (k.get("columns") or [])][:2]
    rows = [[str(x) for x in r][:2] for r in (k.get("rows") or [])][-30:]
    table = " | ".join(cols) + "\n" + "\n".join(" | ".join(r) for r in rows)
    sources = k.get("sources") or []
    names = [s.get("name", "") if isinstance(s, dict) else str(s) for s in sources]
    urls = [s.get("url", "") for s in sources if isinstance(s, dict) and s.get("url")]
    src = ", ".join(n for n in names if n) or "Liner Premium Data"
    official = any(o in src.lower() for o in OFFICIAL_DATA)
    return Evidence(
        evidence_id=evidence_id, grade="A" if official else "B", source="knowledge",
        title=f"[Liner Premium Data] {k.get('title', '')} — {src}", url=urls[0] if urls else "",
        hostname=src, published_date=k.get("dataAsOf") or None,
        snippet=(str(k.get("description", ""))[:400] + "\n" + table)[:1800], knowledge_used=True)


def judge(client: LinerClient, claim: Claim, evidence: list[Evidence], *, as_of: str,
          doc_date: Optional[str]) -> dict:
    system = (PROMPT_DIR / "judge.md").read_text(encoding="utf-8")
    shown = [e for e in evidence if e.source == "knowledge"] + [e for e in evidence if e.source != "knowledge"]
    payload = [{"id": e.evidence_id, "grade": e.grade, "source": e.source, "title": e.title, "url": e.url,
                "date": e.published_date, "excerpt": e.snippet} for e in shown[:9]]
    user = (f"검수 기준일: {as_of}\n문서 작성 기준일: {doc_date or '알 수 없음'}\n"
            f"Claim 유형: {claim.claim_type}\n원문: {claim.text}\n\n근거 발췌(JSON):\n"
            + json.dumps(payload, ensure_ascii=False))
    return client.chat_json(system, user, purpose=f"판정 {claim.claim_id}")


def verify_url_claim(claim: Claim, url_checker: Callable[[str], tuple[Optional[int], str]],
                     checked_on: str) -> ClaimResult:
    status, detail = url_checker(claim.text)
    ev = Evidence(evidence_id="E1", grade="A", source="http", title=f"HTTP 상태 확인: {detail}",
                  url=claim.text, hostname=rules.hostname_of(claim.text),
                  published_date=checked_on, snippet=f"HEAD/GET 결과 {detail}")
    if status in (404, 410):
        return ClaimResult(**claim.model_dump(), verdict="CHANGED", change_kind="replaced", confidence=0.95,
                           current_value=f"HTTP {status} (링크 사망)",
                           proposed_text="링크를 현행 주소로 교체하거나 삭제",
                           reason=f"두 번 모두 {status} 응답 — 페이지가 삭제·이전됨", evidence=[ev],
                           cited_evidence_ids=["E1"])
    if status is not None and status < 400:
        return ClaimResult(**claim.model_dump(), verdict="VALID", confidence=0.9,
                           current_value=f"HTTP {status}",
                           reason="링크는 살아 있음(내용 일치 여부는 확인불가)", evidence=[ev],
                           cited_evidence_ids=["E1"])
    return ClaimResult(**claim.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                       current_value=f"HTTP {status or '접속 실패'}",
                       reason=f"상태 판단 불가({detail}) — 사람이 직접 열어 확인", evidence=[ev])


def verify_claim(client: LinerClient, claim: Claim, *, as_of: str, doc_date: Optional[str], lang: str,
                 max_results: int, allow_knowledge: bool, allow_scholar: bool,
                 url_checker: Callable[[str], tuple[Optional[int], str]] = rules.check_url) -> ClaimResult:
    if claim.claim_type == "URL":
        return verify_url_claim(claim, url_checker, as_of if client.offline_cache else date.today().isoformat())

    try:
        evidence = collect_evidence(client, claim, lang=lang, max_results=max_results,
                                    allow_knowledge=allow_knowledge, allow_scholar=allow_scholar)
    except LinerError as exc:
        if exc.status in (401, 402):
            raise
        return ClaimResult(**claim.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                           reason=f"검색 실패: {exc}")
    if not evidence:
        return ClaimResult(**claim.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                           reason="검색 결과 없음 — 근거가 없으므로 판정하지 않음")

    try:
        out = judge(client, claim, evidence, as_of=as_of, doc_date=doc_date)
    except LinerError as exc:
        if exc.status in (401, 402):
            raise
        return ClaimResult(**claim.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                           reason=f"판정 호출 실패: {exc}", evidence=evidence)
    except (ValueError, KeyError) as exc:
        return ClaimResult(**claim.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                           reason=f"판정 응답 형식 오류: {exc}", evidence=evidence)

    verdict = str(out.get("verdict", "UNVERIFIED")).upper()
    if verdict not in ("VALID", "CHANGED", "UNVERIFIED"):
        verdict = "UNVERIFIED"
    by_id = {e.evidence_id: e for e in evidence}
    cited_ids = [i for i in out.get("evidence_ids") or [] if i in by_id]
    cited = [by_id[i] for i in cited_ids]
    as_of_d = rules.parse_date(as_of) or date.today()
    in_text = out.get("dated_in_text")
    for e in cited:
        written = str(in_text.get(e.evidence_id) or "") if isinstance(in_text, dict) else ""
        when = rules.parse_date(written)
        # LLM 이 지어낸 날짜를 막는다: 공식(A) 페이지 발췌에 글자 그대로 있고 미래가 아닐 때만 인정
        if e.grade == "A" and not e.published_date and when and when <= as_of_d and written in e.snippet:
            e.published_date, e.date_in_text = when.isoformat(), True
    conf = rules.confidence(cited, as_of_d)
    final, downgrade = rules.decide(verdict, cited, conf)
    reason = str(out.get("reason", "")).strip()
    if downgrade:
        reason = f"[{verdict}→{final}] {downgrade}. LLM 사유: {reason}"
    kind = out.get("change_kind") if final == "CHANGED" else None
    return ClaimResult(
        **claim.model_dump(), verdict=final,
        change_kind=kind if kind in ("replaced", "superseded") else ("replaced" if final == "CHANGED" else None),
        confidence=conf if final != "UNVERIFIED" else min(conf, 0.59),
        current_value=str(out.get("current_value") or "") if final != "UNVERIFIED" else str(out.get("current_value") or ""),
        proposed_text=str(out.get("proposed_text") or "") if final == "CHANGED" else "",
        reason=reason, evidence=evidence, cited_evidence_ids=cited_ids)
