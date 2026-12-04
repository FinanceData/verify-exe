"""4단계 파이프라인. CLI(main.py)와 UI(streamlit_app.py)가 같은 함수를 호출한다."""
from __future__ import annotations

import queue
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Optional

import httpx

from . import config, rules
from .claims import extract_claims
from .ingest import ingest
from .liner import CallRecord, LinerAuthError, LinerClient, LinerCreditError
from .models import ClaimResult, DocInfo, EvidenceReport, Summary
from .report import write_all
from .verify import verify_claim

Event = Callable[[str, dict], None]


@dataclass
class Options:
    out: Path = Path("outputs")
    as_of: str = ""  # 비우면 오늘 (오프라인 재현이면 기록한 날)
    lang: str = "ko"
    max_claims: int = 40
    max_results: int = 8
    knowledge: bool = True
    scholar: bool = True
    concurrency: int = 4
    dry_run: bool = False
    offline_cache: bool = False


@dataclass
class RunResult:
    report: Optional[EvidenceReport]
    paths: dict
    aborted: str = ""


def run(path: str | Path, opts: Options, *, on_event: Optional[Event] = None,
        settings: Optional[config.Settings] = None, transport: Optional[httpx.BaseTransport] = None,
        url_checker: Callable = rules.check_url) -> RunResult:
    emit = on_event or (lambda kind, data: None)
    log: list[str] = []
    main_thread = threading.get_ident()
    pending: "queue.SimpleQueue[tuple[str, str, dict]]" = queue.SimpleQueue()

    def say(kind: str, msg: str, **data) -> None:
        # 이벤트 콜백(UI)은 메인 스레드에서만 부른다 — 작업 스레드는 큐에 넣고 메인 스레드가 꺼내 보낸다.
        # (Streamlit 은 작업 스레드에서 화면을 그리면 예외를 낸다)
        if threading.get_ident() != main_thread:
            pending.put((kind, msg, data))
            return
        flush()
        log.append(f"{datetime.now():%H:%M:%S} [{kind}] {msg}")
        emit(kind, {"msg": msg, **data})

    def flush() -> None:
        while True:
            try:
                kind, msg, data = pending.get_nowait()
            except queue.Empty:
                return
            log.append(f"{datetime.now():%H:%M:%S} [{kind}] {msg}")
            emit(kind, {"msg": msg, **data})

    t0 = time.time()
    settings = settings or config.Settings.from_env()
    as_of = opts.as_of or date.today().isoformat()
    if opts.offline_cache and not opts.as_of:
        # 동봉한 기록만 읽는다 — 이후 실행이 남긴 새 검색 결과와 섞이면 같은 결과가 나오지 않는다
        as_of, settings = config.RECORDED_AS_OF, replace(settings, cache_dir=config.RECORDED_CACHE)

    def on_call(rec: CallRecord, total: float) -> None:
        tag = "cache" if rec.cached else "live"
        if rec.api_type.startswith("search"):
            say("call", f"Search {rec.endpoint.rsplit('/', 1)[-1]}{' +knowledge' if rec.api_type.endswith('premium') else ''}"
                        f" · \"{rec.detail[:38]}\" · {rec.n_results} results · "
                        f"{rec.request_id[:12] or '-'} · {tag} · 누적 ${total:.4f}", record=rec, total=total)
        else:
            say("call", f"Router {rec.model or settings.model} · {rec.detail} · {tag} · 누적 ${total:.4f}",
                record=rec, total=total)

    client = LinerClient(settings, transport=transport, offline_cache=opts.offline_cache, on_call=on_call)
    try:
        bal = client.balance()
        if bal:
            say("info", f"Liner 잔액 확인: {bal.get('balance', bal)} ({bal.get('billing_type', '')})")

        # S1
        say("stage", "S1 파싱·청킹", stage=1)
        title, blocks, pages = ingest(path)
        say("info", f"블록 {len(blocks)}개 · {pages}쪽 · 표 {sum(b.type == 'table' for b in blocks)}개", blocks=len(blocks))

        # S2
        say("stage", "S2 검증 대상 추출·분류", stage=2)
        claims, doc_date, dropped = extract_claims(client, blocks, as_of=as_of, max_claims=opts.max_claims)
        say("claims", f"검증 대상 {len(claims)}건 (문서 기준일 {doc_date or '미기재'})",
            claims=[c.model_dump() for c in claims])
        doc = DocInfo(doc_id=Path(path).stem, title=title, as_of=as_of, doc_date=doc_date, pages=pages)
        out_dir = Path(opts.out) / doc.doc_id

        if opts.dry_run:
            rep = EvidenceReport(doc=doc, summary=Summary(total=len(claims)), claims=[])
            paths = write_all(rep, out_dir, claims, client.ledger, dropped, log)
            return RunResult(rep, paths, aborted="dry-run: S1~S2 만 실행")

        # S3
        say("stage", "S3 교차 검증·판정", stage=3)
        results: dict[str, ClaimResult] = {}
        aborted = ""

        def work(c):
            r = verify_claim(client, c, as_of=as_of, doc_date=doc_date, lang=opts.lang,
                             max_results=opts.max_results, allow_knowledge=opts.knowledge,
                             allow_scholar=opts.scholar, url_checker=lambda u: client.check_url(u, url_checker))
            say("verdict", f"{r.claim_id} {r.verdict} ({r.confidence:.2f}) {r.text[:40]}", result=r.model_dump())
            return r

        with ThreadPoolExecutor(max_workers=max(1, opts.concurrency)) as pool:
            futures = {pool.submit(work, c): c for c in claims}
            remaining = set(futures)
            while remaining and not aborted:
                done, remaining = wait(remaining, timeout=0.2, return_when=FIRST_COMPLETED)
                flush()  # 작업 스레드가 쌓은 진행 이벤트를 메인 스레드에서 내보낸다
                for fut in sorted(done, key=lambda f: futures[f].claim_id):
                    c = futures[fut]
                    try:
                        results[c.claim_id] = fut.result()
                    except (LinerAuthError, LinerCreditError) as exc:
                        aborted = str(exc)
                        for f in remaining:
                            f.cancel()
                        say("error", f"즉시 중단: {exc} — 지금까지 결과는 저장합니다")
                        break
                    except Exception as exc:  # Claim 단위 실패 격리
                        detail = f"{type(exc).__name__}: {exc}"
                        say("error", f"{c.claim_id} 실패: {detail}")
                        results[c.claim_id] = ClaimResult(**c.model_dump(), verdict="UNVERIFIED", confidence=0.0,
                                                          reason=f"처리 실패: {detail}")
        flush()

        ordered = [results[c.claim_id] for c in claims if c.claim_id in results]
        # S4
        say("stage", "S4 리포트 생성", stage=4)
        summary = Summary(total=len(ordered),
                          valid=sum(r.verdict == "VALID" for r in ordered),
                          changed=sum(r.verdict == "CHANGED" for r in ordered),
                          unverified=sum(r.verdict == "UNVERIFIED" for r in ordered),
                          elapsed_sec=round(time.time() - t0, 1),
                          cost_usd=client.ledger.cost_usd, api_calls=client.ledger.live_calls)
        rep = EvidenceReport(doc=doc, summary=summary, claims=ordered)
        say("done", f"완료: 변경 {summary.changed} · 유효 {summary.valid} · 확인불가 {summary.unverified} · "
                    f"{summary.elapsed_sec:.0f}초 · ${summary.cost_usd:.4f}", summary=summary.model_dump())
        paths = write_all(rep, out_dir, claims, client.ledger, dropped, log)
        return RunResult(rep, paths, aborted=aborted)
    finally:
        client.close()
