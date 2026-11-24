"""오프라인 테스트용 가짜 Liner API (httpx.MockTransport).

⚠️ 여기의 검색 결과는 **테스트 픽스처**다. 파이프라인 동작(분류·결정표·원칙 3·재시도·캐시)을 키 없이
검증하려고 만든 것이며, 실제 검수 결과가 아니다. 실제 결과는 LINER_API_KEY 로 실행해 얻는다.
값은 2026-11-16 실호출 교차 검증에서 확인한 사실(기준금리·AI 기본법·개인정보위 안내서)을 본떴다.
"""
from __future__ import annotations

import json
from collections import Counter

import httpx

# 가상 교안에서 고를 문장 (block 텍스트에 그대로 있는 문장)
EXTRACT = [
    ("본 교안은 2024년 6월 기준입니다.", "DATE", "교안 기준일", "교안 기준일 2024년 6월"),
    ("현재 OpenAI의 최신 최상위 모델은 GPT-4 Turbo(128K 컨텍스트)입니다.", "TOOL_VERSION", "AI 모델은 수개월마다 바뀜", "OpenAI 최신 모델 2026"),
    ("코딩 벤치마크에서는 Claude 3.5 Sonnet이 1위를 차지하고 있습니다.", "TOOL_VERSION", "벤치마크 순위는 자주 바뀜", "코딩 벤치마크 1위 모델 2026"),
    ("한국은행 기준금리는 3.50%입니다.", "STAT", "금리는 수시로 바뀜", "한국은행 기준금리 최신 발표"),
    ("개인정보보호위원회의 생성형 AI 가이드라인은 2023년 8월에 발표되었습니다.", "LAW", "가이드라인 개정 가능", "\"생성형 AI 개인정보 안내서\" 개인정보보호위원회 최신"),
    ("전자금융거래법 개정안은 2024년 9월 15일부터 시행됩니다.", "LAW", "시행일 확인", "\"전자금융거래법\" 현행 개정 시행일"),
    ("데이터 3법 개정안은 2020년 8월 5일부터 시행되었습니다.", "LAW", "시행일 확인", "\"데이터 3법\" 개정 시행일"),
    ("연구에 따르면 국내 기업의 생성형 AI 도입률은 5.8%에 그칩니다.", "STAT", "통계 인용", "국내 기업 생성형 AI 도입률 조사"),
    ("GPT-4o API 요금은 입력 100만 토큰당 5달러입니다.", "STAT", "요금은 자주 바뀜", "GPT-4o API 요금 가격 최신"),
    ("인공지능 기본법은 2026년 1월에 시행될 예정입니다.", "LAW", "시행일 확인", "\"인공지능 기본법\" 현행 개정 시행일"),
]

R = lambda title, url, date, desc: {"title": title, "url": url, "hostname": httpx.URL(url).host,  # noqa: E731
                                    "faviconUrl": "", "description": desc, "date": date}

SEARCH = {
    "교안 기준일": [],
    "OpenAI 최신 모델": [R("DevDay 2026 recap", "https://openai.com/ko-KR/index/devday-2026-recap", "2026-09-29",
                         "2026년 GPT-6 Astra, GPT-6.1 Sol·Terra 공개")],
    "코딩 벤치마크": [R("커뮤니티 순위 정리", "https://someone.tistory.com/123", None, "요즘 코딩은 이 모델이 최고")],
    "기준금리": [R("통화정책방향", "https://www.bok.or.kr/portal/singl/baseRate/list.do", None, "한국은행 기준금리 추이")],
    "생성형 AI 개인정보": [R("생성형 AI 개발·활용 개인정보 처리 안내서", "https://www.pipc.go.kr/np/cop/bbs/selectBoardArticle.do?nttId=2025",
                          "2025-08-06", "개인정보보호위원회, 생성형 AI 안내서 발간"),
                        R("생성형 AI 이용자 보호 가이드", "https://www.pipc.go.kr/np/cop/bbs/selectBoardArticle.do?nttId=2026",
                          "2026-05-19", "이용자 보호 가이드 발간")],
    "전자금융거래법": [R("전자금융거래법 | 국가법령정보센터", "https://www.law.go.kr/법령/전자금융거래법", None, "전자금융거래법 본문")],
    "데이터 3법": [R("개인정보 보호법 일부개정 시행", "https://www.law.go.kr/lsInfoP.do?lsiSeq=213857", "2020-08-05",
                   "2020년 8월 5일 시행, 가명정보 도입")],
    "도입률": [],
    "GPT-4o API 요금": [R("API Pricing", "https://openai.com/api/pricing/", None, "Pricing for models")],
    "인공지능 기본법": [R("인공지능 발전과 신뢰 기반 조성 등에 관한 기본법", "https://www.law.go.kr/lsInfoP.do?lsiSeq=268543",
                     "2026-01-22", "시행 2026. 1. 22.")],
}
KNOWLEDGE = {  # 실제 응답 형식(2026-11-24 실측): sources 는 문자열 목록, rows 는 문자열
    "policy rate": [{"title": "South Korea Interest Rate", "description": "The interest rate of South Korea is 3.0% as of Oct 2026.",
                     "sources": ["Bank for International Settlements"], "dataAsOf": "2026-10-01",
                     "columns": ["Timestamp", "Interest Rate (Percent) - South Korea", "Interest Rate (Percent) - Japan"],
                     "rows": [["2024-06", "3.5", "0.05"], ["2025-05", "2.5", "0.5"], ["2026-10", "3.0", "1.2"]]}],
}
KNOWLEDGE_QUERY = {"한국은행 기준금리는 3.50%입니다.": "South Korea central bank policy rate"}
JUDGE = {
    "2024년 6월 기준": ("UNVERIFIED", None, [], "", "", "문서 기준일 문장 — 외부 근거로 판정할 대상이 아님"),
    "GPT-4 Turbo": ("CHANGED", "replaced", ["E1"], "GPT-6 계열(2026)", "현재 OpenAI의 최신 모델은 GPT-6 계열입니다(2026년 9월 DevDay 기준).", "DevDay 2026에서 GPT-6 Astra·6.1 공개"),
    "Claude 3.5": ("CHANGED", "replaced", ["E1"], "다른 모델", "…", "블로그 글"),  # D등급 단독 → 하향돼야 함
    "3.50%": ("CHANGED", "replaced", ["E2"], "3.00% (2026-10)", "한국은행 기준금리는 3.00%입니다(2026년 10월 기준).", "BIS 표 2026-10 = 3.0%"),
    "2023년 8월": ("CHANGED", "superseded", ["E1", "E2"], "2025-08 안내서·2026-05 가이드", "개인정보보호위원회는 2023년 8월 이후 2025년 8월 안내서, 2026년 5월 이용자 보호 가이드를 냈습니다.", "최신판 발간"),
    "2024년 9월 15일": ("UNVERIFIED", None, ["E1"], "", "", "법령 페이지에 시행일 발췌 없음"),
    "2020년 8월 5일": ("VALID", None, ["E1"], "2020-08-05 시행", "", "법령정보로 시행일 일치"),
    "5.8%": ("UNVERIFIED", None, [], "", "", "근거 없음"),
    "100만 토큰당 5달러": ("CHANGED", "replaced", ["E1"], "변경됨", "…", "요금표 발췌에 날짜 없음"),  # 날짜 없음 → 하향돼야 함
    "2026년 1월": ("VALID", None, ["E1"], "2026-01-22 시행", "", "법령정보 2026-01-22 시행"),
}


class FakeLiner:
    def __init__(self, *, fail_auth=False, credit_after=None, rate_limit_first=0):
        self.calls = Counter()
        self.bodies: list[dict] = []
        self.fail_auth = fail_auth
        self.credit_after = credit_after
        self.rate_limit_left = rate_limit_first

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def _err(self, status, code, retryable, headers=None):
        return httpx.Response(status, json={"error": {"code": code, "message": code, "retryable": retryable}},
                              headers=headers or {})

    def handle(self, req: httpx.Request) -> httpx.Response:
        path = req.url.path.replace("/api/v1", "")
        body = json.loads(req.content or b"{}")
        self.bodies.append({"path": path, **body})
        if self.fail_auth:
            return self._err(401, "UNAUTHORIZED", False)
        if self.rate_limit_left and path.startswith("/tools"):
            self.rate_limit_left -= 1
            return self._err(429, "rate_limit_exceeded", True, {"Retry-After": "0"})
        self.calls[path] += 1
        if self.credit_after is not None and sum(self.calls.values()) > self.credit_after:
            return self._err(402, "INSUFFICIENT_CREDITS", False)
        if path == "/credits/balance":
            return httpx.Response(200, json={"balance": 199.98, "billing_type": "prepaid"})
        if path in ("/tools/search/web", "/tools/search/scholar"):
            q = body["query"]
            results = next((v for k, v in SEARCH.items() if k in q), [])
            data = {"requestId": f"req-{abs(hash(q)) % 10**8}", "results": results, "totalCount": len(results)}
            if body.get("include_knowledge"):
                data["knowledge"] = next((v for k, v in KNOWLEDGE.items() if k in q), [])
            return httpx.Response(200, json=data)
        if path == "/chat/completions":
            system, user = body["messages"][0]["content"], body["messages"][1]["content"]
            if "검수관" in system:
                blocks = json.loads(user.split("블록 목록(JSON):\n", 1)[1])
                claims = []
                for b in blocks:
                    for text, ctype, why, query in EXTRACT:
                        if text in b["text"]:
                            claims.append({"block_id": b["block_id"], "text": text, "claim_type": ctype, "why": why,
                                           "search_query": query, "knowledge_query": KNOWLEDGE_QUERY.get(text),
                                           "needs_scholar": "연구에" in text, "priority": 1})
                    if "실습용 노트북" in b["text"]:  # 환각 문장 — 원문에 없으므로 버려져야 함
                        claims.append({"block_id": b["block_id"], "text": "실습용 노트북은 지급됩니다.",
                                       "claim_type": "PRODUCT", "search_query": "x", "priority": 3})
                out = {"doc_date": "2024-06", "claims": claims}
            else:
                original = user.split("원문: ", 1)[1].split("\n", 1)[0]
                v, kind, ids, cur, prop, reason = next(val for k, val in JUDGE.items() if k in original)
                out = {"verdict": v, "change_kind": kind, "confidence": 0.9, "current_value": cur,
                       "proposed_text": prop, "reason": reason, "evidence_ids": ids}
            return httpx.Response(200, json={
                "id": f"chatcmpl-{self.calls[path]}", "model": "gpt-6-luna",
                "choices": [{"message": {"role": "assistant", "content": json.dumps(out, ensure_ascii=False)}}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 120}})
        return httpx.Response(404, json={"error": {"code": "NOT_FOUND", "message": path, "retryable": False}})


def fake_url_checker(url: str):
    return (404, "404 → 404") if "archive/2024" in url else (200, "200")
