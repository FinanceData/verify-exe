"""결정론 규칙 — URL 상태, 근거 등급, 신뢰도 공식, 판정 결정표. LLM 없이 확정 가능한 것은 여기서 끝낸다."""
from __future__ import annotations

import re
from datetime import date
from typing import Optional
from urllib.parse import urlparse

import httpx

from .models import Evidence, is_dated_source

# ── 근거 등급 ──────────────────────────────────────────────────────────────
A_SUFFIX = (".go.kr", "korea.kr", ".gov", ".gov.uk", ".europa.eu", "law.go.kr", "bok.or.kr", "fss.or.kr",
            "kofia.or.kr", "krx.co.kr", "dart.fss.or.kr", "bis.org", "imf.org", "oecd.org")
A_VENDOR = ("openai.com", "anthropic.com", "claude.com", "ai.google.dev", "blog.google", "deepmind.google",
            "microsoft.com", "liner.com", "meta.com", "nvidia.com", "python.org", "github.com")
B_SUFFIX = (".or.kr", ".re.kr", ".ac.kr", ".edu", "doi.org", "arxiv.org", "aclanthology.org",
            "kosis.kr", "nia.or.kr", "kisdi.re.kr", "mdpi.com", "nature.com", "sciencedirect.com",
            "spri.kr", "kdi.re.kr", "kci.go.kr")
# 로펌·컨설팅·전문지 — 1차 출처는 아니지만 블로그보다 신뢰 (C)
C_PRO = ("kimchang.com", "leeko.com", "jipyong.com", "shinkim.com", "bkl.co.kr", "yulchon.com", "yoonyang.com",
         "lexology.com", "deloitte.com", "pwc.com", "mckinsey.com", "kpmg.com", "ey.com", "gartner.com")
C_NEWS = ("yna.co.kr", "yonhapnews.co.kr", "chosun.com", "joongang.co.kr", "donga.com", "hani.co.kr",
          "khan.co.kr", "mk.co.kr", "hankyung.com", "sedaily.com", "edaily.co.kr", "etnews.com",
          "zdnet.co.kr", "kbs.co.kr", "mbc.co.kr", "sbs.co.kr", "ytn.co.kr", "news1.kr", "newsis.com",
          "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "nytimes.com", "theverge.com",
          "techcrunch.com", "fnnews.com", "asiae.co.kr", "mt.co.kr", "bizwatch.co.kr")
D_HINT = ("blog.", "tistory.com", "brunch.co.kr", "velog.io", "medium.com", "cafe.naver.com",
          "post.naver.com", "reddit.com", "namu.wiki", "wikipedia.org", "youtube.com", "dcinside.com")

BASE_CONF = {"A": 0.90, "B": 0.80, "C": 0.65, "D": 0.40}


def hostname_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def grade_for(url: str, source: str = "web") -> str:
    host = hostname_of(url)
    if source == "scholar":
        return "B"
    if any(h in host for h in D_HINT):
        return "D"
    if host.endswith(A_SUFFIX) or any(host == v or host.endswith("." + v) for v in A_VENDOR):
        return "A"
    if any(host == n or host.endswith("." + n) for n in C_NEWS + C_PRO):
        return "C"
    if host.endswith(B_SUFFIX) or any(host == b or host.endswith("." + b) for b in B_SUFFIX):
        return "B"
    return "D"


# ── 날짜 ──────────────────────────────────────────────────────────────────
def parse_date(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    m = re.search(r"(\d{4})[-./,년\s]*(\d{1,2})?(?:[-./,월\s]*(\d{1,2}))?", str(s))
    if not m:
        return None
    y, mo, d = int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1)
    if not 1900 < y < 2200:
        return None
    mo = min(max(mo, 1), 12)
    try:
        return date(y, mo, d)
    except ValueError:
        return date(y, mo, 28)


def months_between(older: date, newer: date) -> float:
    return (newer - older).days / 30.4


# ── 신뢰도 공식(명세 §3-5) ─────────────────────────────────────────────────
def confidence(cited: list[Evidence], as_of: date) -> float:
    """등급 기본값 + 0.05×(독립 출처 2개 이상) − 0.20×(근거 발행일 6개월 초과), 상한 0.95."""
    if not cited:
        return 0.0
    best = max(cited, key=lambda e: BASE_CONF[e.grade])
    conf = BASE_CONF[best.grade]
    hosts = {e.hostname for e in cited if e.hostname}
    if len(hosts) >= 2:
        conf += 0.05
    newest = max((parse_date(e.published_date) for e in cited if parse_date(e.published_date)), default=None)
    if newest is None or months_between(newest, as_of) > 6:
        conf -= 0.20
    return round(min(0.95, max(0.0, conf)), 2)


def decide(verdict: str, cited: list[Evidence], conf: float) -> tuple[str, str]:
    """판정 결정표(명세 §3-4). (최종 판정, 하향 사유) 를 돌려준다."""
    if verdict == "CHANGED":
        dated = [e for e in cited if is_dated_source(e)]
        if not dated:
            return "UNVERIFIED", "출처 URL·발행일이 있는 근거 없음 → 판정 폐기(원칙 3)"
        if all(e.grade == "D" for e in dated):
            return "UNVERIFIED", "A등급 1개 또는 독립 출처 2개 이상 조건 미충족"
        # 시점은 dated 가 보증하고, 발행일 없는 공식 페이지(A)도 같은 값을 말하면 뒷받침 근거로 센다
        independent = {e.hostname for e in cited if e.grade != "D"}
        if not any(e.grade == "A" for e in cited) and len(independent) < 2:
            return "UNVERIFIED", "A등급 1개 또는 독립 출처 2개 이상 조건 미충족"
    if verdict == "VALID":
        if not any(e.grade in "AB" for e in cited):
            return "UNVERIFIED", "유효 판정을 뒷받침할 A·B등급(공식·공공·학술) 근거 없음"
    if verdict in ("VALID", "CHANGED") and conf < 0.6:
        return "UNVERIFIED", f"신뢰도 {conf:.2f} < 0.6 (근거는 부록에 남김)"
    return verdict, ""


# ── URL 상태 ──────────────────────────────────────────────────────────────
def check_url(url: str, *, client: Optional[httpx.Client] = None) -> tuple[Optional[int], str]:
    """HEAD 2회(405 면 GET). (최종 상태코드, 설명)."""
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=10.0,
                                    headers={"User-Agent": "Mozilla/5.0 (fact-check link status)"})
    statuses: list[Optional[int]] = []
    last_err = ""
    try:
        for _ in range(2):
            try:
                r = client.head(url)
                if r.status_code in (403, 405, 501):
                    r = client.get(url)
                statuses.append(r.status_code)
                if r.status_code < 400:
                    break
            except httpx.HTTPError as exc:
                statuses.append(None)
                last_err = type(exc).__name__
    finally:
        if own:
            client.close()
    final = statuses[-1]
    if final is None:
        return None, f"접속 실패({last_err}) ×{len(statuses)}"
    return final, " → ".join(str(s) for s in statuses)
