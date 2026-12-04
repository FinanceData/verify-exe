"""명세 §11 테스트·수용 기준을 키 없이 검증한다 (가짜 Liner API 사용)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app import config
from app.ingest import IngestError, ingest
from app.liner import LinerClient, clamp_max_results
from app.models import ClaimResult, Evidence, is_dated_source
from app.pipeline import Options, run
from tests.fake_liner import FakeLiner, fake_url_checker

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "mock_lecture_2024.md"
FAKE_KEY = "test-key-not-real-0000"


def settings(tmp_path) -> config.Settings:
    return config.Settings(api_key=FAKE_KEY, cache_dir=tmp_path / "cache")


def go(tmp_path, fake: FakeLiner, **kw):
    opts = Options(out=tmp_path / "out", as_of="2026-11-24", concurrency=kw.pop("concurrency", 4), **kw)
    return run(SAMPLE, opts, settings=settings(tmp_path), transport=fake.transport(), url_checker=fake_url_checker)


def test_ingest_blocks_and_pages():
    title, blocks, pages = ingest(SAMPLE)
    assert "가상 예제" in title
    assert pages == 24
    assert len(blocks) >= 20
    assert any(b.type == "table" for b in blocks)
    assert all(b.heading_path for b in blocks)


def test_ingest_rejects_unknown_format(tmp_path):
    f = tmp_path / "a.hwpx"
    f.write_text("x")
    with pytest.raises(IngestError):
        ingest(f)


def test_end_to_end(tmp_path):
    fake = FakeLiner()
    res = go(tmp_path, fake)
    rep = res.report
    by = {r.text: r for r in rep.claims}
    # TC-02 : 10~15건, 환각 문장은 버림
    assert 10 <= rep.summary.total <= 15
    assert "실습용 노트북은 지급됩니다." not in by
    dropped = json.loads(res.paths["claims.json"].read_text(encoding="utf-8"))["dropped"]
    assert any("환각" in d["reason"] for d in dropped)
    # 기준금리: knowledge 표(BIS)로 CHANGED
    rate = by["한국은행 기준금리는 3.50%입니다."]
    assert rate.verdict == "CHANGED" and "3.00%" in rate.proposed_text
    assert any(e.knowledge_used for e in rate.evidence)
    # 가이드라인: 보완(superseded)
    assert by["개인정보보호위원회의 생성형 AI 가이드라인은 2023년 8월에 발표되었습니다."].change_kind == "superseded"
    # D등급(블로그) 단독 CHANGED → UNVERIFIED 로 하향
    assert by["코딩 벤치마크에서는 Claude 3.5 Sonnet이 1위를 차지하고 있습니다."].verdict == "UNVERIFIED"
    # 발행일 없는 근거만으로 CHANGED → UNVERIFIED (원칙 3)
    price = by["GPT-4o API 요금은 입력 100만 토큰당 5달러입니다."]
    assert price.verdict == "UNVERIFIED" and "원칙 3" in price.reason
    # 정탐 검증
    assert by["인공지능 기본법은 2026년 1월에 시행될 예정입니다."].verdict == "VALID"
    # TC-04 근거 없음 → UNVERIFIED
    assert by["연구에 따르면 국내 기업의 생성형 AI 도입률은 5.8%에 그칩니다."].verdict == "UNVERIFIED"
    # TC-03 URL 404 → CHANGED + HTTP 상태 기록
    url = next(r for r in rep.claims if r.claim_type == "URL")
    assert url.verdict == "CHANGED" and "404" in url.evidence[0].title
    # 모든 CHANGED 에 시점 있는 출처(URL+발행일, 또는 출처기관+dataAsOf 데이터 표)
    for r in rep.claims:
        if r.verdict == "CHANGED":
            assert any(is_dated_source(e) for e in r.evidence if e.evidence_id in r.cited_evidence_ids)
    rate_k = next(e for e in rate.evidence if e.knowledge_used)
    assert rate_k.grade == "A" and rate_k.published_date == "2026-10-01" and "Japan" not in rate_k.snippet
    # 산출물
    for name in ("report.md", "report.html", "evidence.json", "claims.json", "verdicts.json", "run.log"):
        assert res.paths[name].exists()
    # 비용 원장
    assert rep.summary.cost_usd > 0 and rep.summary.api_calls > 0


def test_scholar_and_knowledge_flags(tmp_path):
    fake = FakeLiner()
    go(tmp_path, fake)
    web = [b for b in fake.bodies if b["path"] == "/tools/search/web"]
    # snake_case 로만 보낸다 (카멜케이스는 무시되고 $2 과금 — 실측)
    assert all("include_knowledge" in b and "includeKnowledge" not in b for b in web)
    # Premium Data 는 시장·거시 수치(기준금리) 1건만, 짧은 영어 knowledge_query 로 따로 부른다
    prem = [b for b in web if b["include_knowledge"]]
    assert len(prem) == 1 and prem[0]["query"] == "South Korea central bank policy rate" and "lang" not in prem[0]
    assert fake.calls["/tools/search/scholar"] == 1       # '연구에 따르면' 문장만


def test_no_knowledge_mode_costs_less(tmp_path):
    fake = FakeLiner()
    go(tmp_path, fake, knowledge=False)
    assert not any(b.get("include_knowledge") for b in fake.bodies if b["path"] == "/tools/search/web")


def test_cache_second_run_no_live_calls(tmp_path):  # TC-08
    go(tmp_path, FakeLiner())
    fake2 = FakeLiner()
    res = go(tmp_path, fake2)
    assert fake2.calls["/tools/search/web"] == 0 and fake2.calls["/chat/completions"] == 0
    assert res.report.summary.api_calls == 0


def test_offline_cache_mode(tmp_path):
    go(tmp_path, FakeLiner())
    opts = Options(out=tmp_path / "out2", as_of="2026-11-24", offline_cache=True)
    res = run(SAMPLE, opts, settings=config.Settings(api_key="", cache_dir=tmp_path / "cache"),
              url_checker=fake_url_checker)
    assert res.report.summary.total >= 10


def test_bundled_replay_any_day_without_network(tmp_path):
    """동봉한 기록 재현은 날짜·키·인터넷과 무관하게 같은 결과여야 한다 (현장 시연 대비)."""
    def no_network(url):
        raise AssertionError("오프라인 재현이 인터넷에 접속함")

    # 나중에 새로 검수하면 같은 검색어의 응답이 바뀌어 저장된다
    for f in (config.RECORDED_CACHE / "web").glob("*.json"):
        (tmp_path / "web").mkdir(exist_ok=True)
        (tmp_path / "web" / f.name).write_text('{"requestId": "new", "results": []}', encoding="utf-8")
    res = run(SAMPLE, Options(out=tmp_path / "out", offline_cache=True),
              settings=config.Settings(api_key="", cache_dir=tmp_path), url_checker=no_network)
    s = res.report.summary
    assert (s.changed, s.valid, s.unverified) == (4, 0, 6) and s.api_calls == 0
    assert res.report.doc.as_of == config.RECORDED_AS_OF


def test_unauthorized_aborts(tmp_path):  # TC-09 류
    from app.liner import LinerAuthError
    with pytest.raises(LinerAuthError):
        go(tmp_path, FakeLiner(fail_auth=True))


def test_missing_key_message(tmp_path):
    from app.liner import LinerAuthError
    with pytest.raises(LinerAuthError, match="LINER_API_KEY is not set"):
        LinerClient(config.Settings(api_key=""))


def test_insufficient_credits_saves_partial(tmp_path):  # TC-06
    res = go(tmp_path, FakeLiner(credit_after=12), concurrency=1)
    assert "INSUFFICIENT_CREDITS" in res.aborted
    assert res.paths["report.md"].exists()
    assert res.report.summary.total < 11


def test_rate_limit_retry(tmp_path):  # TC-07
    res = go(tmp_path, FakeLiner(rate_limit_first=2), concurrency=1)
    assert res.report.summary.total >= 10


def test_dry_run_no_search(tmp_path):
    fake = FakeLiner()
    res = go(tmp_path, fake, dry_run=True)
    assert fake.calls["/tools/search/web"] == 0
    assert res.aborted.startswith("dry-run")


def test_schema_rejects_changed_without_source():  # TC-05
    base = dict(claim_id="C-01", block_id="B001", heading_path="x", page=1, text="t", claim_type="STAT",
                verdict="CHANGED", confidence=0.9)
    with pytest.raises(ValidationError):
        ClaimResult(**base, evidence=[Evidence(evidence_id="E1", grade="A", source="web", url="https://a.go.kr")],
                    cited_evidence_ids=["E1"])
    ClaimResult(**base, evidence=[Evidence(evidence_id="E1", grade="A", source="web", url="https://a.go.kr",
                                           published_date="2026-01-01")], cited_evidence_ids=["E1"])


def test_events_only_on_main_thread(tmp_path):
    """UI(Streamlit)는 작업 스레드에서 화면을 그리면 예외 → 이벤트 콜백은 메인 스레드에서만 불려야 한다."""
    import threading
    main = threading.get_ident()
    seen = []

    def on_event(kind, data):
        if threading.get_ident() != main:
            raise RuntimeError("event from worker thread")
        seen.append(kind)

    opts = Options(out=tmp_path / "out", as_of="2026-11-24", concurrency=4)
    res = run(SAMPLE, opts, on_event=on_event, settings=settings(tmp_path), transport=FakeLiner().transport(),
              url_checker=fake_url_checker)
    assert seen.count("verdict") == res.report.summary.total
    assert not any(r.reason.startswith("처리 실패") for r in res.report.claims)


def test_changed_needs_dated_source_plus_corroboration():
    from app.rules import decide
    ev = lambda i, g, host, d: Evidence(evidence_id=i, grade=g, source="web", url=f"https://{host}", hostname=host, published_date=d)  # noqa: E731
    official, news, blog = ev("E1", "A", "bok.or.kr", None), ev("E2", "C", "hankyung.com", "2026-11-26"), ev("E3", "D", "blog.x", "2026-11-26")
    assert decide("CHANGED", [official, news], .9)[0] == "CHANGED"     # 날짜 있는 기사 + 공식 페이지
    assert decide("CHANGED", [news], .9)[0] == "UNVERIFIED"            # 기사 하나뿐
    assert decide("CHANGED", [official], .9)[0] == "UNVERIFIED"        # 시점을 모름
    assert decide("CHANGED", [official, blog], .9)[0] == "UNVERIFIED"  # 시점 근거가 블로그뿐


def test_date_written_on_official_page(tmp_path):
    """발행일이 빈 공식 페이지라도 발췌에 시점이 적혀 있으면 인정하고, 지어낸 날짜는 거른다."""
    from app.models import Claim
    from app.verify import verify_claim

    class Stub:
        offline_cache, quoted, host = False, "2026, 11월 26일", "www.bok.or.kr"
        def search_web(self, *a, **k):
            return {"results": [{"title": "기준금리 추이", "url": f"https://{self.host}/x", "date": None,
                                 "description": "2026, 11월 26일, 3.25"}]}
        def chat_json(self, *a, **k):
            return {"verdict": "CHANGED", "proposed_text": "3.25%", "evidence_ids": ["E1"], "dated_in_text": {"E1": self.quoted}}

    def verdict(**kw):
        s = Stub(); s.__dict__.update(kw)
        c = Claim(claim_id="C-01", block_id="B1", heading_path="", page=1, text="기준금리는 3.50%", claim_type="STAT", search_query="q")
        return verify_claim(s, c, as_of="2026-12-04", doc_date=None, lang="ko", max_results=8, allow_knowledge=False, allow_scholar=False)

    ok = verdict()
    assert ok.verdict == "CHANGED" and ok.evidence[0].when == "2026-11-26 (본문 표기)"
    assert verdict(quoted="2026년 12월 1일").verdict == "UNVERIFIED"   # 발췌에 없는 날짜
    assert verdict(host="blog.naver.com").verdict == "UNVERIFIED"      # 공식 페이지가 아님


def test_grade_matches_whole_domain():
    from app.rules import grade_for
    assert grade_for("https://www.ey.com/kr") == "C" and grade_for("https://justinmckelvey.com/x") == "D"


def test_clamp_max_results():
    assert clamp_max_results(99) == 20 and clamp_max_results(0) == 1 and clamp_max_results(8) == 8


def test_key_never_written(tmp_path):  # TC-12 류
    res = go(tmp_path, FakeLiner())
    for p in list(res.paths.values()) + list((tmp_path / "cache").rglob("*.json")):
        assert FAKE_KEY not in Path(p).read_text(encoding="utf-8")


def test_no_hardcoded_keys_in_source():  # TC-12
    for p in (ROOT / "app").rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "sk-" not in text.replace('"sk-"', "")
