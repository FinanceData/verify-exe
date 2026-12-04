"""웹 화면 — verify_exe ui. CLI 와 같은 pipeline.run() 을 호출한다."""
from __future__ import annotations

import tempfile
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from app import config
from app.ingest import IngestError
from app.liner import LinerError
from app.models import CHANGE_KIND_KO, TYPE_KO, VERDICT_KO, ClaimResult
from app.pipeline import Options, run

COLOR = {"CHANGED": "#e8772e", "UNVERIFIED": "#8a94a6", "VALID": "#1f9d61"}
STAGES = ["문서 읽기", "검증할 문장 고르기", "근거 검색·판정", "리포트 만들기"]

st.set_page_config(page_title="VERIFY.exe", page_icon="✅", layout="wide")
settings = config.Settings.from_env()


def card(r: ClaimResult) -> str:
    """판정 카드. 문서·검색 결과에서 온 글자는 모두 escape 한다."""
    label = VERDICT_KO[r.verdict]
    if r.verdict == "CHANGED" and r.change_kind:
        label += f" · {CHANGE_KIND_KO[r.change_kind]}"
    if r.proposed_text:
        body = (f"<div style='background:rgba(230,60,60,.10);border-radius:8px;padding:8px 12px;text-decoration:line-through'>{escape(r.text)}</div>"
                f"<div style='background:rgba(31,157,97,.14);border-radius:8px;padding:8px 12px;margin-top:6px;font-weight:600'>{escape(r.proposed_text)}</div>")
    else:
        body = f"<div style='font-weight:600'>{escape(r.text)}</div>"
    cited = [e for e in r.evidence if e.evidence_id in r.cited_evidence_ids]
    sources = ""
    for e in cited:
        name = escape(e.title or e.hostname)
        if e.url.startswith(("https://", "http://")):
            name = f"<a href='{escape(e.url, quote=True)}' target='_blank' rel='noopener'>{name}</a>"
        sources += f"<li>{name} · {escape(e.published_date or '발행일 없음')} · {e.grade}등급</li>"
    return (f"<div style='border:1px solid rgba(128,128,128,.28);border-left:5px solid {COLOR[r.verdict]};border-radius:12px;padding:14px 18px;word-break:keep-all;overflow-wrap:anywhere'>"
            f"<div style='font-size:14px;margin-bottom:8px'><b style='color:{COLOR[r.verdict]}'>{label}</b> · {TYPE_KO[r.claim_type]} · {r.page}쪽 · 신뢰도 {r.confidence:.2f}</div>"
            f"{body}<div style='font-size:14px;opacity:.8;margin-top:8px'>{escape(r.reason)}</div>"
            f"<ul style='font-size:14px;margin:8px 0 0;padding-left:20px'>{sources}</ul></div>")


with st.sidebar:
    st.subheader("검수 설정")
    as_of = st.date_input("검수 기준일", value=date.today())
    max_claims = st.slider("최대 검증 문장 수", 5, 100, 40, help="많을수록 시간과 비용이 늘어납니다.")
    knowledge = st.toggle("수치를 데이터 표로 대조", value=True, help="금리·환율 등을 Liner Premium Data 로 확인합니다.")
    scholar = st.toggle("연구 인용을 논문으로 확인", value=True, help="Liner Scholar 검색을 씁니다.")
    with st.expander("Liner API 사용 지점"):
        st.markdown("- 문장 추출·판정: `/chat/completions`\n- 웹 근거: `/tools/search/web`\n"
                    "- 수치 대조: 같은 API + `include_knowledge`\n- 논문: `/tools/search/scholar`")

st.title("VERIFY.exe")
st.caption("낡은 교안·보고서에서 바뀐 사실을 찾아 출처와 함께 수정안을 제안합니다.")

source = st.segmented_control("문서", ["내 문서", "샘플 교안"], default="내 문서" if settings.api_key else "샘플 교안",
                              required=True, label_visibility="collapsed")
upload, replay = None, False
if source == "내 문서":
    upload = st.file_uploader("교안·보고서 (.md .txt .pdf)", type=["md", "txt", "pdf"])
else:
    replay = st.toggle(f"저장된 기록으로 재현 ({config.RECORDED_AS_OF} 실행, 비용 없음)", value=True,
                       help="API 키와 인터넷 없이 실제 실행 결과를 다시 보여 줍니다. 끄면 지금 새로 검수합니다.")

need_key = not settings.api_key and not replay
if need_key:
    st.warning(f"API 키가 없습니다. `{config.ENV_FILE}` 파일에 `LINER_API_KEY=키` 를 넣고 새로고침해 주세요.")

if st.button("검수 시작", type="primary", disabled=need_key or (source == "내 문서" and upload is None)):
    st.session_state.pop("result", None)
    with st.status("검수를 시작합니다", expanded=True) as status:
        log = st.container(height=260)

        def on_event(kind: str, data: dict) -> None:
            if kind == "stage":
                n = data["stage"]
                status.update(label=f"{n}/4 {STAGES[n - 1]}")
            log.text(data["msg"])

        out = config.HOME / "outputs"
        if replay:  # 기록은 기본 설정으로 실행한 것이라 왼쪽 설정을 쓰지 않는다
            opts = Options(out=out, offline_cache=True)
        else:
            opts = Options(out=out, as_of=as_of.isoformat(), max_claims=max_claims, knowledge=knowledge, scholar=scholar)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = config.SAMPLE
                if upload is not None:
                    path = Path(tmp) / Path(upload.name).name
                    path.write_bytes(upload.getvalue())
                res = run(path, opts, on_event=on_event, settings=settings)
        except (LinerError, IngestError) as exc:
            status.update(label="검수하지 못했습니다", state="error")
            st.error(str(exc))
            st.stop()
        status.update(label="검수 완료", state="complete", expanded=False)
    # 다운로드·탭 조작으로 화면이 다시 그려져도 결과가 남도록 보관한다
    st.session_state["result"] = {"report": res.report, "aborted": res.aborted, "replay": replay,
                                  "files": {n: res.paths[n].read_bytes() for n in ("report.html", "report.md", "evidence.json")}}

if result := st.session_state.get("result"):
    rep, s = result["report"], result["report"].summary
    st.divider()
    st.subheader(rep.doc.title)
    if result["aborted"]:
        st.warning(result["aborted"])
    cols = st.columns(4)
    cols[0].metric("변경됨", f"{s.changed}건")
    cols[1].metric("확인불가", f"{s.unverified}건")
    cols[2].metric("유효", f"{s.valid}건")
    if result["replay"]:
        cols[3].metric("비용", "0원", help=f"{config.RECORDED_AS_OF} 실행 기록을 재현했습니다.")
    else:
        cols[3].metric("비용", f"약 {s.cost_usd * config.KRW_PER_USD:,.0f}원", help=f"Liner 호출 {s.api_calls}회 · {s.elapsed_sec:.0f}초")

    groups = [("CHANGED", "고칠 문장"), ("UNVERIFIED", "직접 확인할 문장"), ("VALID", "그대로 둘 문장")]
    tabs = st.tabs([f"{name} {sum(r.verdict == v for r in rep.claims)}" for v, name in groups])
    for tab, (verdict, _) in zip(tabs, groups):
        with tab:
            items = [r for r in rep.claims if r.verdict == verdict]
            for r in items:
                st.html(card(r))
            if not items:
                st.caption("해당하는 문장이 없습니다.")

    with st.container(horizontal=True):
        for name, label in (("report.html", "리포트 (HTML)"), ("report.md", "리포트 (Markdown)"), ("evidence.json", "근거 데이터 (JSON)")):
            st.download_button(label, result["files"][name], file_name=f"{rep.doc.doc_id}_{name}", on_click="ignore")
