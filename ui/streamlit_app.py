"""Streamlit 3화면 — ① 입력 ② 진행(실시간 로그) ③ 결과. CLI 와 같은 pipeline.run() 을 호출한다."""
from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.liner import LinerAuthError  # noqa: E402
from app.models import CHANGE_KIND_KO, TYPE_KO, VERDICT_KO  # noqa: E402
from app.pipeline import Options, run  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title="VERIFY.exe — 최신화 팩트체크", page_icon="✅", layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem}
.vcard{border-radius:14px;padding:14px 16px;border:1px solid rgba(128,128,128,.25);margin-bottom:10px}
.vcard.CHANGED{border-left:5px solid #ff8a3d}.vcard.VALID{border-left:5px solid #2fbf71}.vcard.UNVERIFIED{border-left:5px solid #9aa3b5}
.del{background:rgba(255,80,80,.12);border-radius:8px;padding:6px 10px;text-decoration:line-through}
.ins{background:rgba(47,191,113,.15);border-radius:8px;padding:6px 10px;margin-top:4px}
.small{font-size:13px;opacity:.75}
</style>""", unsafe_allow_html=True)

st.title("VERIFY.exe")
st.caption("낡은 교안·보고서를 넣으면 어디가 언제 틀렸고 무엇으로 고쳐야 하는지, 출처 링크와 함께 돌려줍니다.")

settings = config.Settings.from_env()

with st.sidebar:
    st.subheader("Liner API 호출 지점")
    st.markdown("""
| 단계 | 호출 |
|---|---|
| Claim 추출 | `POST /chat/completions` (liner-gpt-router) |
| 웹 근거 | `POST /tools/search/web` |
| 수치 대조 | 같은 API + `include_knowledge` 표 |
| 학술 근거 | `POST /tools/search/scholar` |
| 판정·수정안 | `POST /chat/completions` |
| 잔액 | `GET /credits/balance` (무료) |
""")
    st.caption("키는 .env 의 LINER_API_KEY 에서만 읽고 화면·로그에 출력하지 않습니다.")
    st.write("API 키:", "✅ 설정됨" if settings.api_key else "❌ 없음 (.env 확인)")

# ① 입력
st.header("① 문서 넣기")
c1, c2, c3 = st.columns([3, 1, 1])
with c1:
    up = st.file_uploader("교안·보고서 (.md .txt .pdf)", type=["md", "txt", "pdf"])
    use_sample = st.checkbox("가상 교안 샘플 사용 (samples/mock_lecture_2024.md)", value=up is None)
with c2:
    as_of = st.date_input("검수 기준일", value=date.today())
    max_claims = st.number_input("검증 건수 상한", 5, 100, 40)
with c3:
    knowledge = st.toggle("수치 표 대조(knowledge)", value=True)
    scholar = st.toggle("학술 검색(Scholar)", value=True)
    offline = st.toggle("오프라인 캐시 재현", value=not settings.api_key)
start = st.button("검수 시작", type="primary", use_container_width=True)

if start:
    if use_sample or up is None:
        doc_path = ROOT / "samples" / "mock_lecture_2024.md"
    else:
        tmp = Path(tempfile.mkdtemp()) / up.name
        tmp.write_bytes(up.getvalue())
        doc_path = tmp

    # ② 진행
    st.header("② 진행")
    stages = ["S1 파싱·청킹", "S2 검증 대상 추출", "S3 교차 검증·판정", "S4 리포트"]
    prog = st.progress(0, text="시작")
    cost_box = st.empty()
    log_box = st.container(height=320)

    def on_event(kind: str, data: dict) -> None:
        if kind == "stage":
            n = data.get("stage", 1)
            prog.progress(int((n - 1) / 4 * 100), text=stages[n - 1])
        elif kind == "call":
            log_box.markdown(f"<span class='small'>↳ {data['msg']}</span>", unsafe_allow_html=True)
            cost_box.metric("누적 Liner 비용", f"${data['total']:.4f}")
        elif kind == "verdict":
            r = data["result"]
            log_box.markdown(f"**{r['claim_id']} {VERDICT_KO[r['verdict']]}** · {r['text'][:70]}")
        elif kind in ("claims", "info", "done", "error"):
            log_box.markdown(data["msg"])

    try:
        res = run(doc_path, Options(out=ROOT / "outputs", as_of="" if offline else as_of.isoformat(), max_claims=int(max_claims),
                                    knowledge=knowledge, scholar=scholar, offline_cache=offline),
                  on_event=on_event, settings=settings)
    except LinerAuthError as exc:
        st.error(str(exc))
        st.stop()
    except Exception as exc:
        st.error(f"실행 실패: {exc}")
        st.stop()
    prog.progress(100, text="완료")

    # ③ 결과
    rep = res.report
    st.header("③ 결과")
    if res.aborted:
        st.warning(res.aborted)
    s = rep.summary
    m = st.columns(5)
    m[0].metric("변경됨", s.changed)
    m[1].metric("유효", s.valid)
    m[2].metric("확인불가", s.unverified)
    m[3].metric("소요", f"{int(s.elapsed_sec // 60)}분 {int(s.elapsed_sec % 60)}초")
    m[4].metric("Liner 비용", f"${s.cost_usd:.4f}", f"약 {s.cost_usd * config.KRW_PER_USD:,.0f}원 · {s.api_calls}회",
                delta_color="off")
    order = {"CHANGED": 0, "UNVERIFIED": 1, "VALID": 2}
    for r in sorted(rep.claims, key=lambda r: (order[r.verdict], r.claim_id)):
        label = VERDICT_KO[r.verdict] + (f"({CHANGE_KIND_KO[r.change_kind]})" if r.verdict == "CHANGED" and r.change_kind else "")
        body = (f"<div class='del'>{r.text}</div><div class='ins'>{r.proposed_text}</div>"
                if r.verdict == "CHANGED" and r.proposed_text else f"<div>{r.text}</div>")
        cited = [e for e in r.evidence if e.evidence_id in r.cited_evidence_ids] or r.evidence[:2]
        links = "<br>".join(f"<a href='{e.url}' target='_blank'>{e.title or e.url}</a> · {e.grade}등급 · {e.published_date or '발행일 없음'}"
                            for e in cited if e.url)
        st.markdown(f"<div class='vcard {r.verdict}'><b>{r.claim_id} · {label}</b> "
                    f"<span class='small'>{TYPE_KO[r.claim_type]} · p.{r.page} · 신뢰도 {r.confidence:.2f}</span>"
                    f"{body}<div class='small'>{r.reason}</div><div class='small'>{links}</div></div>",
                    unsafe_allow_html=True)
    html_path = res.paths.get("report.html")
    if html_path and Path(html_path).exists():
        st.download_button("report.html 다운로드", Path(html_path).read_bytes(), file_name="report.html",
                           mime="text/html", use_container_width=True)
    st.download_button("evidence.json 다운로드", Path(res.paths["evidence.json"]).read_bytes(),
                       file_name="evidence.json", mime="application/json")
