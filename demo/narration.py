"""내레이션 생성 — 장면마다 문단 전체를 한 번에 합성(자연스러운 억양)하고, 소리의 쉼으로 자막 타이밍(timing.js)을 만든다.

음성 엔진은 demo/voice.py (기본: Liner Gateway TTS). 합성 후 Scribe 받아쓰기로 대본과 대조해 어긋나면 다시 합성한다.

각 문장은 (자막 표기, 발음 표기) 쌍. 숫자·영문은 발음 표기에서 한글로 풀어 쓴다.
결과/실행 장면 문장은 demo/data.js(실행 결과)에서 숫자를 채운다.
"""
from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "audio"
LEAD_IN = 0.7   # 장면 시작 후 첫 문장까지
GAP = 0.28      # 문장 사이
TAIL = 1.4      # 마지막 문장 뒤 여유

DIG = "영일이삼사오육칠팔구"


def ko_num(n: int) -> str:
    """정수를 한글 수사로 (TTS 가 숫자를 영어로 읽는 일을 막는다)."""
    if n == 0:
        return "영"
    units = ["", "십", "백", "천"]
    out = ""
    s = str(n)
    if n >= 10000:
        return ko_num(n // 10000) + "만" + (ko_num(n % 10000) if n % 10000 else "")
    for i, ch in enumerate(s):
        d = int(ch)
        u = units[len(s) - i - 1]
        if d == 0:
            continue
        out += ("" if d == 1 and u else DIG[d]) + u
    return out


NATIVE = ["영", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉", "열", "열한", "열두", "열세", "열네",
          "열다섯", "열여섯", "열일곱", "열여덟", "열아홉", "스무"]


def cnt(n: int) -> str:
    """'건' 앞 고유어 수사 (열 건, 세 건)."""
    return NATIVE[n] if 0 <= n <= 20 else ko_num(n)


def load_run() -> dict:
    txt = (HERE / "data.js").read_text(encoding="utf-8")
    return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])


def script(run: dict) -> dict[str, list[tuple[str, str]]]:
    s = run["summary"]
    n = lambda v: ko_num(int(v))  # noqa: E731
    parts_d = [f"변경 {s['changed']}건"] + ([f"유효 {s['valid']}건"] if s["valid"] else []) + [f"확인불가 {s['unverified']}건"]
    parts_s = [f"변경 {cnt(s['changed'])} 건"] + ([f"유효 {cnt(s['valid'])} 건"] if s["valid"] else []) + \
              [f"확인 불가 {cnt(s['unverified'])} 건"]
    secs = int(round(s["elapsed_sec"]))
    return {
        "s1": [
            ("VERIFY.exe — 교안·보고서 최신화 팩트체크 에이전트입니다.",
             "베리파이 닷 이엑스이. 교안과 보고서를 최신 상태로 되돌리는 팩트체크 에이전트입니다."),
        ],
        "s2": [
            ("금융·AI 강사로 매년 스무 건 넘는 교안을 직접 고쳐 왔습니다.",
             "저는 금융과 에이아이를 가르치며 매년 스무 건 넘는 교안을 직접 고쳐 왔습니다."),
            ("문제는 '낡았다는 사실'을 모른다는 것입니다.", "문제는 낡았다는 사실을 모른다는 것입니다."),
            ("25쪽 교안 한 건, 문장마다 검색해 원문과 대조하면 4시간이 걸립니다.",
             "이십오 쪽 교안 한 건을 문장마다 검색해 원문과 대조하면 네 시간이 걸립니다."),
            ("그사이 금융위원회는 하루에 5건의 규정변경예고를 올리고,",
             "그사이 금융위원회는 하루에 다섯 건의 규정 변경 예고를 올리고,"),
            ("금융투자협회 법규 제·개정은 1,449건이 쌓였습니다.",
             "금융투자협회 법규 제정과 개정은 천사백사십구 건이 쌓였습니다."),
            ("2024년 교안의 기준금리 3.50%는, 지금 3.00%입니다.",
             "이천이십사 년 교안의 기준금리 삼 점 오 퍼센트는, 지금 삼 퍼센트입니다."),
            ("연 20건이면 80시간, 근 열흘이 사라집니다.", "일 년에 스무 건이면 팔십 시간, 근 열흘이 사라집니다."),
        ],
        "s3": [
            ("문서를 넣으면 네 단계가 자동으로 흐릅니다.", "문서를 넣으면 네 단계가 자동으로 흐릅니다."),
            ("읽고, 검증할 문장을 고르고, Liner 검색으로 근거를 모아 판정하고, 리포트를 씁니다.",
             "문서를 읽고, 검증할 문장을 고르고, 라이너 검색으로 근거를 모아 판정하고, 수정 제안 리포트를 씁니다."),
            ("원칙은 세 가지. 자동 반영은 없습니다.", "원칙은 세 가지입니다. 첫째, 자동 반영은 없습니다."),
            ("모르면 '확인불가'로 남깁니다.", "둘째, 모르면 확인 불가로 남깁니다."),
            ("출처와 발행일이 없는 판정은 버립니다.", "셋째, 출처와 발행일이 없는 판정은 버립니다."),
        ],
        "s4": [
            (f"직접 만든 가상 교안 {run['doc']['pages']}쪽을 넣었습니다.",
             f"직접 만든 가상 교안 {n(run['doc']['pages'])} 쪽을 넣었습니다."),
            (f"Liner 라우터가 검증 대상 문장 {s['total']}건을 골라냅니다.",
             f"라이너 라우터가 검증 대상 문장 {cnt(s['total'])} 건을 골라냅니다."),
            ("문장마다 검색어를 만들어 Liner 웹 검색을 호출하고,",
             "문장마다 검색어를 만들어 라이너 웹 검색을 호출하고,"),
            ("금리 같은 수치는 Premium Data 표를, 연구 인용은 Scholar 검색을 씁니다.",
             "금리 같은 수치는 프리미엄 데이터 표를, 연구 인용은 스칼라 검색을 씁니다."),
            ("오른쪽 터미널에 호출마다 검색어, 결과 수, 요청 ID, 누적 비용이 그대로 찍힙니다.",
             "오른쪽 터미널에는 호출마다 검색어와 결과 수, 요청 아이디, 누적 비용이 그대로 찍힙니다."),
            ("판정이 끝난 문장부터 왼쪽 목록에 결과가 칠해집니다.",
             "판정이 끝난 문장부터 왼쪽 목록에 결과가 칠해집니다."),
        ],
        "s5": [
            (f"{s['total']}건 중 " + ", ".join(parts_d) + f". {secs}초, 비용 ${s['cost_usd']:.2f}.",
             f"{cnt(s['total'])} 건 중 " + ", ".join(parts_s) + f". {ko_num(secs)} 초, 비용은 백 원 남짓입니다."
             if s["cost_usd"] * 1334 < 150 else f"{cnt(s['total'])} 건 중 " + ", ".join(parts_s) + "입니다."),
            ("확인불가가 많아 보여도 숨기지 않습니다.", "확인 불가가 많아 보여도 숨기지 않습니다."),
            ("근거가 블로그 하나뿐이거나 발행일이 없으면, 그럴듯하게 메우지 않고 사람에게 넘깁니다.",
             "근거가 블로그 하나뿐이거나 발행일이 없으면, 그럴듯하게 메우지 않고 사람에게 넘깁니다."),
        ],
        "s6": [
            ("변경 제안은 원문에 줄을 긋고 수정안을 붙입니다.", "변경 제안은 원문에 줄을 긋고 수정안을 붙입니다."),
            ("근거마다 출처, 발행일, 등급이 따라옵니다.", "근거마다 출처와 발행일, 등급이 따라옵니다."),
            ("새 판이 나온 지침은 '틀림'이 아니라 '보완'으로 구분합니다.",
             "새 판이 나온 지침은 틀림이 아니라 보완으로 구분합니다."),
            ("숫자는 Liner Premium Data 표와 직접 대조합니다.", "숫자는 라이너 프리미엄 데이터 표와 직접 대조합니다."),
            ("결과는 HTML 리포트와 근거 JSON 파일로 떨어집니다.",
             "결과는 결재에 붙일 수 있는 에이치티엠엘 리포트와 근거 제이슨 파일로 떨어집니다."),
        ],
        "s7": [
            ("Liner Model API와 Search API를 둘 다 핵심 기능에 씁니다.",
             "라이너 모델 에이피아이와 서치 에이피아이를 둘 다 핵심 기능에 씁니다."),
            ("라우터로 문장을 고르고 판정하며, 웹·Premium Data·Scholar 검색으로 근거를 모읍니다.",
             "라우터로 문장을 고르고 판정하며, 웹 검색과 프리미엄 데이터, 스칼라 검색으로 근거를 모읍니다."),
            ("숫자가 필요 없는 문장은 Premium Data를 꺼서 검색 단가를 절반으로 줄입니다.",
             "숫자가 필요 없는 문장은 프리미엄 데이터를 꺼서 검색 단가를 절반으로 줄입니다."),
            ("실측 단가로 환산하면 실무 문서 한 건에 약 1,300원, 저가 모드로는 약 280원.",
             "실측 단가로 환산하면 실무 문서 한 건에 약 천삼백 원, 저가 모드로는 약 이백팔십 원입니다."),
            ("네 시간짜리 일이 천 원 안팎으로 바뀝니다.", "네 시간짜리 일이 천 원 안팎으로 바뀝니다."),
        ],
        "s8": [
            ("검증 유형과 판정 규칙이 같아서, 문서만 바꾸면 그대로 작동합니다.",
             "검증 유형과 판정 규칙이 같아서, 문서만 바꾸면 그대로 작동합니다."),
            ("상품설명서와 약관, 공공기관 지침, 사내 규정, 시험 문항까지.",
             "금융사 상품설명서와 약관, 공공기관 지침, 사내 규정, 시험 문항까지."),
            ("실행은 세 줄이면 됩니다.", "실행은 세 줄이면 됩니다."),
        ],
        "s9": [
            ("모르면 모른다고 말하는 검수 에이전트, VERIFY.exe였습니다.",
             "모르면 모른다고 말하는 검수 에이전트, 베리파이 닷 이엑스이였습니다."),
        ],
    }


def main() -> None:
    from voice import Voice, sentence_spans, similarity, wav_len

    run = load_run()
    sc = script(run)
    v = Voice()
    AUDIO.mkdir(exist_ok=True)
    for old in AUDIO.glob("*.wav"):
        old.unlink()
    timing: dict[str, dict] = {"_voice": v.label()}
    report = []
    for sid, sents in sc.items():
        speak = " ".join(sp for _, sp in sents)
        shown = " ".join(d for d, _ in sents)
        dst = AUDIO / f"{sid}.wav"
        best_sim, best_path = -1.0, None
        for attempt in range(3):  # 받아쓰기 일치도가 낮으면 다시 합성, 가장 나은 것을 쓴다
            cand = AUDIO / f"{sid}.try{attempt}.wav"
            v.synth(speak, cand)
            heard = v.transcribe(cand)
            # 받아쓰기는 숫자를 아라비아 숫자로 적으므로(스무 건 → 20건) 자막 표기와 발음 표기 중 높은 쪽
            sim = max(similarity(speak, heard), similarity(shown, heard))
            if sim > best_sim:
                best_sim, best_path = sim, cand
            if sim >= 0.88:
                break
        best_path.replace(dst)
        for leftover in AUDIO.glob(f"{sid}.try*.wav"):
            leftover.unlink()
        best = (best_sim, "")
        spans = sentence_spans(dst, [sp for _, sp in sents])
        subs = [{"a": round(LEAD_IN + a, 2), "b": round(LEAD_IN + b + 0.25, 2), "text": disp}
                for (disp, _), (a, b) in zip(sents, spans)]
        d = wav_len(dst)
        timing[sid] = {"dur": round(LEAD_IN + d + TAIL, 2), "wav": dst.name, "at": LEAD_IN, "subs": subs}
        report.append(f"{sid}: {d:5.1f}s · 받아쓰기 일치 {best[0]:.2f}")
    (HERE / "timing.js").write_text("window.TIMING = " + json.dumps(timing, ensure_ascii=False, indent=1) + ";\n",
                                    encoding="utf-8")
    total = sum(x["dur"] for k, x in timing.items() if not k.startswith("_"))
    print("\n".join(report))
    print(f"voice: {v.label()} · speech-fit total {total:.1f}s")


if __name__ == "__main__":
    main()
