"""기획서 PDF(A4 2쪽) 생성 — uv run --group media python docs/make_proposal.py → dist/VERIFY-exe_proposal.pdf"""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "VERIFY-exe_proposal.pdf"

pdfmetrics.registerFont(TTFont("Malgun", "C:/Windows/Fonts/malgun.ttf"))
pdfmetrics.registerFont(TTFont("MalgunB", "C:/Windows/Fonts/malgunbd.ttf"))
pdfmetrics.registerFontFamily("Malgun", normal="Malgun", bold="MalgunB", italic="Malgun", boldItalic="MalgunB")

INK, MUTE, ACC, LINE, SOFT = (colors.HexColor(c) for c in ("#141821", "#5d6578", "#2f5fe0", "#dfe3ec", "#f3f5fa"))
def S(name: str, **kw) -> ParagraphStyle:
    base = {"fontName": "Malgun", "textColor": INK, "wordWrap": "CJK", "alignment": TA_LEFT}
    return ParagraphStyle(name, **{**base, **kw})
TITLE = S("t", fontSize=17, leading=21, fontName="MalgunB")
SUB = S("s", fontSize=8.8, leading=12.6, textColor=MUTE)
H = S("h", fontSize=10.6, leading=14, fontName="MalgunB", textColor=ACC, spaceBefore=6, spaceAfter=2.5)
B = S("b", fontSize=8.5, leading=12.4)
SM = S("sm", fontSize=7.6, leading=10.4)
SMB = S("smb", fontSize=7.6, leading=10.4, fontName="MalgunB")


def table(rows, widths, head=True, font=SM):
    data = [[Paragraph(str(c), SMB if (head and i == 0) else font) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], hAlign="LEFT")
    st = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), SOFT))
    t.setStyle(TableStyle(st))
    return t


def main() -> None:
    rep = json.loads((ROOT / "examples" / "live_run_2026-11-24" / "evidence.json").read_text(encoding="utf-8"))
    s = rep["summary"]
    W = 182  # 본문 폭 mm
    story = [
        Paragraph("VERIFY.exe — 교안·보고서 최신화 팩트체크 에이전트", TITLE),
        Spacer(1, 2),
        Paragraph("Liner .EXE-THON 2026 예선 기획서 · 낡은 교안·보고서를 넣으면 <b>어디가 언제 틀렸고 무엇으로 고쳐야 하는지</b>를 "
                  "출처 링크·발행일과 함께 돌려주는 에이전트. 대화창 챗봇이 아니라 수정 제안 리포트(HTML·MD)와 근거 파일(JSON)이 "
                  "떨어지는 실행 도구다. 이름의 .exe 는 강의 현장의 검수 노하우를 '실행되는 도구'로 만든다는 뜻이며, 실제 구현은 Python CLI·웹 화면이다.", SUB),
        Spacer(1, 4),
        table([["실측 (2026-11-24, 가상 교안 24쪽)", "값"],
               ["검증 대상 · 판정", f"{s['total']}건 — 변경 {s['changed']} · 유효 {s['valid']} · 확인불가 {s['unverified']} (확인불가도 숨기지 않고 보고)"],
               ["소요 · 비용", f"{s['elapsed_sec']:.0f}초 · Liner 호출 {s['api_calls']}회 · ${s['cost_usd']:.3f} (약 {s['cost_usd'] * 1334:,.0f}원)"],
               ["원칙", "모든 '변경됨'에 출처 URL+발행일(또는 출처기관+dataAsOf 데이터 표) 필수 — 없으면 판정 폐기"]], [52, W - 52]),

        Paragraph("1. 문제 정의 — 매년 같은 문서를 다시 쓰는 사람들", H),
        Paragraph("<b>누가.</b> 금융·AI 강사와 컨설턴트, 금융사 상품·약관 검수 담당, 공공기관 지침 개정 담당. 공통점은 <b>작년 문서를 올해 다시 쓰는 사람</b>이다. "
                  "<b>무엇이.</b> 교안·보고서 속 법규·제도·수치·도구 버전·요금·URL은 1년이면 수십 곳이 낡는다. 진짜 문제는 <b>낡았다는 사실을 모른다</b>는 것. "
                  "Ctrl+F로는 못 찾고, 문장마다 검색해 원문과 대조해야 한다. AI 도구는 3~6개월, 금융 규제는 수시로 바뀐다.", B),
        Paragraph("<b>근거.</b> 금융위원회 규정변경예고는 2026-10-02 하루에만 5건, 금융투자협회 법규 제·개정은 누적 1,449건(2026-11-13). "
                  "2024년 교안의 \"기준금리 3.50%\"는 2026년 10월 3.00%다(BIS · Liner Premium Data). "
                  "<b>얼마나.</b> 1인 강사 기준 A4 25쪽 교안 1건(검증 대상 120~150문장): 대상 찾기 40분 + 근거 검색·대조 2시간 30분 + 수정안 50분 = <b>4시간</b>. "
                  "연 20건이면 80시간(근 10일, 당사자 경험치 추정). 강의 중 틀린 수치를 말하는 비용은 시간으로 환산되지 않는다.", B),

        Paragraph("2. 해결 방식 — 전문가의 검수 기준을 파이프라인으로", H),
        table([["단계", "하는 일", "산출물"],
               ["① 파싱·청킹", "PDF·MD·TXT에서 문단·표 블록 추출, 목차 경로·쪽 번호 유지", "블록 목록"],
               ["② 검증 대상 추출", "Liner Router가 '시간이 지나면 틀릴 수 있는 사실'만 골라 6종 분류(법규·수치·제도·도구 버전·URL·일정)하고 검색어 생성. 원문에 없는 문장은 코드가 버림(환각 차단)", "claims.json"],
               ["③ 교차 검증·판정", "Liner Search로 근거 수집 → Router가 발췌만 보고 판정 → 결정론 결정표가 한 번 더 걸러 냄. URL은 HEAD 요청으로 즉시 판정", "유효 / 변경됨 / 확인불가"],
               ["④ 리포트", "원문↔수정안 diff, 근거표(등급·발행일), 호출·비용 원장", "report.html · report.md · evidence.json · run.log"]],
              [26, 112, W - 138]),
        Spacer(1, 3),
        Paragraph("<b>설계 원칙.</b> ① <b>자동 반영 없음</b> — 모든 수정은 제안, 사람이 승인한 것만 반영(evidence.json의 human_review). "
                  "② <b>모르면 '확인불가'</b> — 근거가 부족하면 메우지 않는다. ③ <b>출처 없는 판정은 버린다</b> — pydantic 스키마가 출처 없는 '변경됨' 저장을 거부한다. "
                  "근거 등급 A(정부·공식) / B(공공·학술) / C(언론·로펌) / D(블로그, 단독 근거 금지)와 신뢰도 0.6 미만 하향 규칙을 코드로 강제한다.", B),
        Paragraph("<b>실제 판정 예.</b> \"기준금리 3.50%\" → Premium Data의 BIS 시계열과 한국은행 페이지로 <b>3.00%(2026년 10월)</b> 수정 제안. "
                  "\"GPT-4o 요금 100만 토큰당 5달러\" → LLM은 '$2.50으로 변경'이라 답했지만 근거가 블로그뿐이라 결정표가 <b>확인불가로 하향</b>. "
                  "그럴듯한 답보다 결재에 붙일 수 있는 근거를 우선한다.", B),

        Paragraph("3. Liner API 활용 방식 — Model API와 Search API를 둘 다 핵심에", H),
        table([["용도", "호출", "활용 포인트"],
               ["검증 대상 추출·판정", "POST /chat/completions (liner-gpt-router-1.0)", "JSON 강제, temperature 0, 판정은 검색 발췌만 근거로. 응답 model 필드로 실제 응답 모델·토큰 비용을 기록"],
               ["웹 근거 수집", "POST /tools/search/web, include_knowledge:false", "Claim별 검색어 자동 생성, title·url·date를 근거로 저장. 숫자가 필요 없으면 Premium Data를 꺼서 $1/1,000건"],
               ["수치 직접 대조", "같은 API, include_knowledge:true", "금리·환율·주가는 Premium Data 정형 표(columns/rows)로 원문 숫자와 직접 비교 — 웹 본문 파싱 오류 제거"],
               ["학술 근거", "POST /tools/search/scholar", "'연구에 따르면' 류는 원논문·발행연도·인용수로 확인. $0.30/1,000건, 2 req/s를 별도 제어"],
               ["운영", "GET /credits/balance", "실행 전 잔액 확인(무료). 응답 캐시(7일)로 재실행 비용 0, retryable 기준 재시도, 401·402 즉시 중단"]],
              [28, 56, W - 84]),
        Spacer(1, 3),
        Paragraph("<b>실호출로 찾아 반영한 것.</b> include_knowledge는 snake_case로만 꺼진다(카멜케이스는 $2 과금) · knowledge 표는 한국어 긴 검색어엔 안 붙고 "
                  "짧은 영어 구문에 붙는다 → 수치 Claim만 영어 knowledge_query를 따로 생성 · max_results 범위 초과에도 200 → 클라이언트 클램프 · "
                  "results[].date가 null인 경우가 흔함 → 발행일로 승격 금지 · routing_strategy는 라우터 모델에만 허용.", B),
        Paragraph("<b>비용(실측 단가).</b> 판정 1회 $0.0064(라우터, 응답 모델 gpt-6.1-sol·terra) / $0.00045(저가 모드 gpt-6-luna). "
                  "실무 문서 120문장 환산 <b>약 1,300원(기본)·약 280원(저가 모드)</b>(청구 기준 최대 15% 높을 수 있음).저가 모드는 같은 샘플에서 추출이 10→8건으로 줄고 변경 1건을 놓쳐 기본값은 품질 쪽에 둔다. "
                  "기획 단계의 '200~350원'은 실제 실행으로 다시 재서 고쳤다. 4시간짜리 일이 천 원 안팎으로 바뀐다.", B),

        Paragraph("4. 확장성과 임팩트", H),
        Paragraph("검증 대상 유형(법규·수치·제도·버전·URL·일정)과 판정 규칙이 문서 종류와 무관하므로 <b>문서만 바꾸면 그대로 작동</b>한다.", B),
        table([["대상 조직·직무", "문서", "검증 대상", "기대 효과"],
               ["금융사 준법·상품기획", "상품설명서·약관", "금소법 설명의무, 약관 규제, 금리·수수료", "심의 반려 사전 차단, 건당 검토 시간 단축"],
               ["공공기관 정책·민원", "지침·안내문·매뉴얼", "상위 법령 개정, 시행일, 지원 한도", "개정 누락 사고 방지"],
               ["기업 IT·보안", "사내 규정·매뉴얼", "도구 버전·라이선스·정책 변경", "연 1회 전수 점검 자동화"],
               ["교육·자격", "교안·시험문항", "통계·사례·도구 버전", "강사 1인 연 80시간(추정) 절감"],
               ["의료·제약", "학술 근거 자료", "논문 인용·발행연도", "Scholar로 인용 검증"]],
              [34, 34, 62, W - 130]),
        Spacer(1, 3),
        Paragraph("<b>다음 단계.</b> ① 같은 문서를 월 1회 자동 재검수하는 '최신화 구독'(지속 모델) ② HWPX·DOCX 입력, 승인분 자동 반영(--apply) "
                  "③ 법령 Claim은 국가법령정보센터 본문을 직접 열어 시행일 대조 — 이번 실측 확인불가 7건 중 4건이 법령·지침이었고, "
                  "공식 페이지 발췌에 시행일이 없거나 발행일이 비었거나 공식 출처가 검색되지 않아 확정하지 못했다. "
                  "<b>실행력.</b> 금융권 IT·PMO를 거쳐 2017년부터 전업 AI·데이터 강사로 매년 20여 건의 교안을 직접 고쳐 온 당사자가 만들었다.", B),

        Paragraph("5. 실측 판정 전체 (2026-11-24, Liner API 실호출 · 가상 교안 24쪽)", H),
        table([["#", "원문 (가상 교안)", "판정", "핵심 근거 · 사유"]] + [
            [c["claim_id"], c["text"][:44] + ("…" if len(c["text"]) > 44 else ""),
             {"CHANGED": "변경됨" + ("(보완)" if c.get("change_kind") == "superseded" else ""),
              "VALID": "유효", "UNVERIFIED": "확인불가"}[c["verdict"]],
             (lambda cited: (" · ".join(f"{e['grade']} {e['hostname'][:28]} {e['published_date'] or '발행일 없음'}" for e in cited[:2])
                             + (" — " + c["reason"].split("]")[1].split(".")[0].strip() if c["reason"].startswith("[") else "")))(
                 [e for e in c["evidence"] if e["evidence_id"] in c["cited_evidence_ids"]])]
            for c in rep["claims"]], [11, 70, 20, W - 101]),
        Spacer(1, 2),

        Paragraph("6. 데이터 규정과 개발 범위", H),
        Paragraph("시연 문서는 <b>직접 만든 가상 교안</b>이며 회사 내부 문서·영업비밀·고객 정보·개인정보를 쓰지 않았다(scripts/check_samples.py로 개인정보 패턴 0건 확인). "
                  "API 키는 .env에서만 읽고 코드·로그·캐시에 남기지 않는다(테스트로 검증). <b>기존 결과물은 없고</b>, 기획·API 교차 검증(11/12~16)과 "
                  "코드 전체·가상 교안·실측 실행(11/24)은 모두 대회 기간 중 신규 작성이다. 키 없이도 동봉한 실측 응답으로 결과를 재현할 수 있다(--offline-cache).", B),
    ]

    OUT.parent.mkdir(parents=True, exist_ok=True)

    def footer(c, doc):
        c.saveState()
        c.setFont("Malgun", 7)
        c.setFillColor(MUTE)
        c.drawString(14 * mm, 8 * mm, "VERIFY.exe · Liner .EXE-THON 2026 예선 기획서")
        c.drawRightString(A4[0] - 14 * mm, 8 * mm, f"{doc.page} / 2")
        c.restoreState()

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=12 * mm,
                            bottomMargin=13 * mm, title="VERIFY.exe 기획서", author="VERIFY.exe")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    import pymupdf
    n = len(pymupdf.open(OUT))
    print(f"wrote {OUT} · {n} pages")
    if n > 2:
        raise SystemExit("2쪽을 넘었습니다 — 내용을 줄이세요")


if __name__ == "__main__":
    main()
