"""S4 리포트 — report.md / report.html(오프라인 단일 파일) / evidence.json / verdicts.json / claims.json / run.log."""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path

from . import config
from .liner import Ledger
from .models import CHANGE_KIND_KO, TYPE_KO, VERDICT_KO, Claim, ClaimResult, EvidenceReport


def _label(r: ClaimResult) -> str:
    if r.verdict == "CHANGED" and r.change_kind:
        return f"변경됨({CHANGE_KIND_KO[r.change_kind]})"
    return VERDICT_KO[r.verdict]


def _cited(r: ClaimResult):
    ids = set(r.cited_evidence_ids)
    return [e for e in r.evidence if e.evidence_id in ids]


def _src(e) -> str:
    d = e.published_date or "발행일 없음"
    return f"[{e.title or e.hostname}]({e.url}) ({d}, {e.grade}등급)" if e.url else f"{e.title} ({d})"


def _cell(s: str) -> str:
    return (s or "").replace("|", "\\|").replace("\n", " ")


def write_markdown(rep: EvidenceReport, path: Path) -> None:
    s = rep.summary
    krw = s.cost_usd * config.KRW_PER_USD
    L = [f"# 최신화 검수 리포트 — {rep.doc.title}", "",
         f"- 문서 `{rep.doc.doc_id}` · {rep.doc.pages}쪽 · 문서 기준일 {rep.doc.doc_date or '미기재'} · 검수 기준일 {rep.doc.as_of}",
         f"- 생성 {datetime.now():%Y-%m-%d %H:%M} · 모든 수정은 **제안**이며 사람이 승인한 것만 반영합니다.", "",
         "## 요약", "",
         f"- 검증 대상 **{s.total}건** · 변경 **{s.changed}** · 유효 **{s.valid}** · 확인불가 **{s.unverified}**",
         f"- 소요 {int(s.elapsed_sec // 60)}분 {int(s.elapsed_sec % 60)}초 · Liner 호출 {s.api_calls}회 · 비용 ${s.cost_usd:.4f} (약 {krw:,.0f}원)", ""]

    changed = [r for r in rep.claims if r.verdict == "CHANGED"]
    if changed:
        L += ["## 변경 제안", "", "| # | 위치 | 원문 | 수정안 | 근거 |", "|---|---|---|---|---|"]
        for r in changed:
            src = "<br>".join(_cell(_src(e)) for e in _cited(r)[:2])
            L.append(f"| {r.claim_id} | p.{r.page} {_cell(r.heading_path)} | {_cell(r.text)} | "
                     f"{_cell(r.proposed_text)} | {src} |")
        L.append("")

    L += ["## 전체 판정", "", "| # | 유형 | 판정 | 신뢰도 | 원문 | 현재 값 |", "|---|---|---|---|---|---|"]
    for r in rep.claims:
        L.append(f"| {r.claim_id} | {TYPE_KO[r.claim_type]} | {_label(r)} | {r.confidence:.2f} | "
                 f"{_cell(r.text)} | {_cell(r.current_value)} |")
    L.append("")

    L += ["## 상세", ""]
    for r in rep.claims:
        L += [f"### {r.claim_id} · {_label(r)} · {TYPE_KO[r.claim_type]}", "",
              f"- 위치: p.{r.page} · {r.heading_path}", f"- 원문: {r.text}"]
        if r.proposed_text:
            L.append(f"- 수정안: **{r.proposed_text}**")
        L.append(f"- 사유: {r.reason}")
        L.append(f"- 검색어: `{r.search_query}`" if r.search_query else "- 검색어: (HTTP 상태 확인)")
        for e in _cited(r):
            L.append(f"  - 근거 {e.evidence_id}: {_src(e)}")
        L.append("")

    unv = [r for r in rep.claims if r.verdict == "UNVERIFIED"]
    L += ["## 확인불가 목록 (사람 확인 필요)", ""]
    L += [f"- {r.claim_id} p.{r.page} — {r.text} → {r.reason}" for r in unv] or ["- 없음"]
    L.append("")
    path.write_text("\n".join(L), encoding="utf-8")


CSS = """
:root{--bg:#0b0d12;--panel:#141821;--ink:#e9edf5;--mute:#8b93a7;--line:#252b38;--ok:#2fbf71;--chg:#ff8a3d;--unv:#9aa3b5;--acc:#5b8cff}
@media (prefers-color-scheme: light){:root{--bg:#f6f7fb;--panel:#fff;--ink:#141821;--mute:#5d6578;--line:#e3e6ee}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Pretendard","Malgun Gothic",system-ui,sans-serif}
main{max-width:1080px;margin:0 auto;padding:32px 16px 80px}h1{font-size:26px;margin:0 0 4px}.meta{color:var(--mute);font-size:13px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:24px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}.card b{display:block;font-size:30px;line-height:1.1}
.card span{color:var(--mute);font-size:13px}.chg b{color:var(--chg)}.ok b{color:var(--ok)}.unv b{color:var(--unv)}
.item{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--unv);border-radius:12px;padding:16px 18px;margin:12px 0}
.item.CHANGED{border-left-color:var(--chg)}.item.VALID{border-left-color:var(--ok)}
.head{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--mute)}
.pill{border-radius:999px;padding:2px 10px;font-weight:700;font-size:12px;background:var(--line);color:var(--ink)}
.CHANGED .pill.v{background:var(--chg);color:#111}.VALID .pill.v{background:var(--ok);color:#111}
.diff{margin:10px 0;display:grid;gap:6px}.del{background:rgba(255,80,80,.12);border-radius:8px;padding:8px 10px;text-decoration:line-through;text-decoration-color:rgba(255,80,80,.6)}
.ins{background:rgba(47,191,113,.14);border-radius:8px;padding:8px 10px}.txt{padding:4px 0}
.reason{color:var(--mute);font-size:14px}.ev{font-size:13px;margin:6px 0 0;padding-left:18px}.ev a{color:var(--acc);word-break:break-all}
h2{margin-top:36px;font-size:18px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid var(--line);padding:6px;text-align:left;vertical-align:top}
"""


def write_html(rep: EvidenceReport, path: Path, ledger: Ledger) -> None:
    e = html.escape
    s = rep.summary
    krw = s.cost_usd * config.KRW_PER_USD
    parts = [f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>검수 리포트 — {e(rep.doc.title)}</title><style>{CSS}</style></head><body><main>",
             f"<h1>최신화 검수 리포트</h1><div class='meta'>{e(rep.doc.title)} · {rep.doc.pages}쪽 · 문서 기준일 {e(rep.doc.doc_date or '미기재')} · 검수 기준일 {e(rep.doc.as_of)}</div>",
             "<div class='cards'>",
             f"<div class='card chg'><b>{s.changed}</b><span>변경됨</span></div>",
             f"<div class='card ok'><b>{s.valid}</b><span>유효</span></div>",
             f"<div class='card unv'><b>{s.unverified}</b><span>확인불가</span></div>",
             f"<div class='card'><b>{int(s.elapsed_sec // 60)}:{int(s.elapsed_sec % 60):02d}</b><span>소요 시간</span></div>",
             f"<div class='card'><b>${s.cost_usd:.3f}</b><span>Liner 비용 · 약 {krw:,.0f}원 · {s.api_calls}회</span></div></div>",
             "<p class='meta'>모든 수정은 제안입니다. 사람이 승인한 것만 최종본에 반영하세요. 출처 URL·발행일이 없는 판정은 폐기했고, 근거가 부족하면 확인불가로 남겼습니다.</p>"]
    order = {"CHANGED": 0, "UNVERIFIED": 1, "VALID": 2}
    for r in sorted(rep.claims, key=lambda r: (order[r.verdict], r.claim_id)):
        parts.append(f"<div class='item {r.verdict}'><div class='head'><span class='pill v'>{e(_label(r))}</span>"
                     f"<span class='pill'>{e(TYPE_KO[r.claim_type])}</span><span>{r.claim_id} · p.{r.page} · {e(r.heading_path)}</span>"
                     f"<span>신뢰도 {r.confidence:.2f}</span></div><div class='diff'>")
        if r.verdict == "CHANGED" and r.proposed_text:
            parts.append(f"<div class='del'>{e(r.text)}</div><div class='ins'>{e(r.proposed_text)}</div>")
        else:
            parts.append(f"<div class='txt'>{e(r.text)}</div>")
        parts.append(f"</div><div class='reason'>{e(r.reason)}</div><ul class='ev'>")
        for ev in _cited(r) or r.evidence[:2]:
            link = f"<a href='{e(ev.url)}'>{e(ev.title or ev.url)}</a>" if ev.url else e(ev.title)
            parts.append(f"<li>{ev.evidence_id} · {ev.grade}등급 · {e(ev.published_date or '발행일 없음')} · {link}</li>")
        parts.append("</ul></div>")
    parts.append("<h2>Liner API 호출 원장</h2><table><tr><th>endpoint</th><th>유형</th><th>내용</th><th>결과</th><th>비용</th><th>requestId</th></tr>")
    for c in ledger.records:
        parts.append(f"<tr><td>{e(c.endpoint)}</td><td>{e(c.api_type)}{' (cache)' if c.cached else ''}</td><td>{e(c.detail)}</td>"
                     f"<td>{c.n_results or ''}</td><td>${c.cost_usd:.4f}</td><td>{e(c.request_id[:18])}</td></tr>")
    parts.append("</table></main></body></html>")
    path.write_text("".join(parts), encoding="utf-8")


def write_all(rep: EvidenceReport, out_dir: Path, claims: list[Claim], ledger: Ledger,
              dropped: list[dict], log_lines: list[str]) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {k: out_dir / k for k in ("claims.json", "evidence.json", "verdicts.json",
                                      "report.md", "report.html", "run.log")}
    paths["claims.json"].write_text(json.dumps(
        {"claims": [c.model_dump() for c in claims], "dropped": dropped}, ensure_ascii=False, indent=2), encoding="utf-8")
    paths["evidence.json"].write_text(rep.model_dump_json(indent=2), encoding="utf-8")
    paths["verdicts.json"].write_text(json.dumps(
        [{"claim_id": r.claim_id, "verdict": r.verdict, "change_kind": r.change_kind, "confidence": r.confidence,
          "proposed_text": r.proposed_text} for r in rep.claims], ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(rep, paths["report.md"])
    write_html(rep, paths["report.html"], ledger)
    log = list(log_lines) + ["", "# Liner API 호출 원장"]
    for c in ledger.records:
        log.append(f"{datetime.fromtimestamp(c.t):%H:%M:%S} {c.endpoint:<22} {c.api_type:<19} "
                   f"{'cache' if c.cached else 'live ':<5} n={c.n_results:<3} ${c.cost_usd:.6f} "
                   f"req={c.request_id} model={c.model} :: {c.detail}")
    log.append(f"합계: live {ledger.live_calls}회 · ${ledger.cost_usd:.6f}")
    paths["run.log"].write_text("\n".join(log), encoding="utf-8")
    return paths
