window.RUN = {
 "source": "live",
 "doc": {
  "doc_id": "mock_lecture_2024",
  "title": "2024년 금융 AI 활용 실무 교안 (가상 예제 — 교육용으로 작성)",
  "as_of": "2026-11-24",
  "doc_date": "2024-06",
  "pages": 24
 },
 "summary": {
  "total": 10,
  "valid": 0,
  "changed": 3,
  "unverified": 7,
  "elapsed_sec": 50.8,
  "cost_usd": 0.081828,
  "api_calls": 16
 },
 "claims": [
  {
   "id": "C-01",
   "type": "TOOL_VERSION",
   "page": 4,
   "verdict": "CHANGED",
   "kind": "superseded",
   "conf": 0.9,
   "text": "현재 OpenAI의 최신 최상위 모델은 GPT-4 Turbo(128K 컨텍스트)입니다.",
   "proposed": "OpenAI는 GPT-6을 ChatGPT에 전 세계적으로 배포 중이라고 발표했습니다(2026년 10월 7일 기준).",
   "current": "GPT-6의 ChatGPT 전 세계 배포 발표",
   "reason": "공식 발표 E2가 GPT-6의 배포를 명시하므로 GPT-4 Turbo를 최신 모델로 소개하는 표현은 대체되어야 합니다. 다만 최신 최상위 모델의 정확한 명칭과 컨텍스트 크기는 발췌만으로 확정할 수 없습니다.",
   "evidence": [
    {
     "title": "GPT-6 and Intelligent UI for everyone",
     "host": "openai.com",
     "url": "https://openai.com/index/gpt-6-for-everyone/",
     "date": "2026-10-07",
     "grade": "A",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-02",
   "type": "TOOL_VERSION",
   "page": 5,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.59,
   "text": "코딩 벤치마크에서는 Claude 3.5 Sonnet이 1위를 차지하고 있습니다.",
   "proposed": "",
   "current": "",
   "reason": "제공된 근거에는 코딩 벤치마크의 종류나 최신 순위가 제시되어 있지 않습니다. E4와 E8에 후속 모델이 언급되지만, 이것만으로 Claude 3.5 Sonnet의 현재 코딩 벤치마크 1위 여부를 확인하거나 순위가 바뀌었다고 판정할 수 없습니다.",
   "evidence": [
    {
     "title": "Claude Platform 릴리스 노트",
     "host": "platform.claude.com",
     "url": "https://platform.claude.com/docs/ko/release-notes/overview",
     "date": null,
     "grade": "A",
     "knowledge": false
    },
    {
     "title": "[Claude] 2026년 Claude(클로드) 모델 비교 - Opus, Sonnet, Haiku 특징 정리",
     "host": "leevigong.tistory.com",
     "url": "https://leevigong.tistory.com/30",
     "date": "2026-03-19",
     "grade": "D",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-03",
   "type": "STAT",
   "page": 6,
   "verdict": "CHANGED",
   "kind": "replaced",
   "conf": 0.95,
   "text": "한국은행 기준금리는 3.50%입니다.",
   "proposed": "한국은행 기준금리는 3.00%입니다(2026년 10월 기준).",
   "current": "3.00%",
   "reason": "E9의 시계열에서 최신 행인 2026년 10월 금리는 3.0%로, 원문의 3.50%와 다릅니다. 한국은행 공식 페이지 E2도 기준금리 3.00% 유지를 명시합니다.",
   "evidence": [
    {
     "title": "한국은행",
     "host": "bok.or.kr",
     "url": "https://www.bok.or.kr/portal/main/main.do",
     "date": null,
     "grade": "A",
     "knowledge": false
    },
    {
     "title": "[Liner Premium Data] South Korea Interest Rate — Bank for International Settlements",
     "host": "Bank for International Settlements",
     "url": "",
     "date": "2026-10-01",
     "grade": "A",
     "knowledge": true
    }
   ]
  },
  {
   "id": "C-04",
   "type": "LAW",
   "page": 7,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.59,
   "text": "개인정보보호위원회의 생성형 AI 가이드라인은 2023년 8월에 발표되었습니다.",
   "proposed": "",
   "current": "",
   "reason": "E1은 2025년 8월의 「생성형 인공지능(AI) 개발·활용을 위한 개인정보 처리 안내서」를 확인해 주지만, 원문이 지칭하는 가이드라인과 동일하거나 이를 대체한 문서인지는 명시하지 않습니다. 제공된 근거만으로는 2023년 8월 발표 여부나 해당 문서의 개정·대체 여부를 확인할 수 없습니다.",
   "evidence": [
    {
     "title": "생성형 인공지능(AI) 개발·활용을 위한 개인정보 처리 안내서 (2025-08)",
     "host": "pipc.go.kr",
     "url": "https://pipc.go.kr/np/cop/bbs/selectBoardArticle.do?bbsId=BS074&mCode=C020010000&nttId=11410",
     "date": "2025-08-06",
     "grade": "A",
     "knowledge": false
    },
    {
     "title": "생성형 인공지능(AI) 개발·활용을 위한 개인정보 처리 안내서 (2025.8.)",
     "host": "privacy.go.kr",
     "url": "https://www.privacy.go.kr/front/bbs/bbsView.do?bbsNo=BBSMSTR_000000000049&bbscttNo=20836",
     "date": null,
     "grade": "A",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-05",
   "type": "LAW",
   "page": 9,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.59,
   "text": "전자금융거래법 개정안은 2024년 9월 15일부터 시행됩니다.",
   "proposed": "",
   "current": "",
   "reason": "공식 법령 발췌 E1에는 해당 개정안의 시행일이 없고, E8도 '2024년 9월 예상'만 제시하여 2024년 9월 15일 시행을 확인할 수 없습니다. E7의 2026년 12월 17일 시행 예정 개정법이 원문과 동일한 개정안인지도 확인되지 않아 변경으로 판정할 수 없습니다.",
   "evidence": [
    {
     "title": "전자금융거래법 > 법령 > 본문",
     "host": "law.go.kr",
     "url": "https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%EC%A0%84%EC%9E%90%EA%B8%88%EC%9C%B5%EA%B1%B0%EB%9E%98%EB%B2%95",
     "date": null,
     "grade": "A",
     "knowledge": false
    },
    {
     "title": "전자금융거래법 개정안 국회 본회의 통과 및 공포 - Kim & Chang",
     "host": "kimchang.com",
     "url": "https://www.kimchang.com/ko/insights/detail.kc?sch_section=4&idx=33494",
     "date": "2025-12-24",
     "grade": "C",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-06",
   "type": "LAW",
   "page": 11,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.5,
   "text": "데이터 3법 개정안은 2020년 8월 5일부터 시행되었습니다.",
   "proposed": "",
   "current": "2020년 8월 5일 시행",
   "reason": "[VALID→UNVERIFIED] 유효 판정을 뒷받침할 A·B등급(공식·공공·학술) 근거 없음. LLM 사유: 2020년 8월 5일자 E8은 데이터 3법이 당일 본격 시행된다고 명시해 원문의 시행일을 확인해 준다. E2의 시행 예정일도 같은 날짜이나, 직접 확인 근거가 공식 출처는 아니라는 한계가 있다.",
   "evidence": [
    {
     "title": "개정 데이터 3법 시행일 안내 - Kim & Chang",
     "host": "kimchang.com",
     "url": "https://www.kimchang.com/ko/insights/detail.kc?sch_section=4&idx=20884",
     "date": null,
     "grade": "C",
     "knowledge": false
    },
    {
     "title": "'데이터 3법' 마침내 시행...동의없는 개인정보 이용·가명정보 결합 방법은",
     "host": "byline.network",
     "url": "https://byline.network/2020/08/4-70/",
     "date": "2020-08-05",
     "grade": "D",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-07",
   "type": "STAT",
   "page": 13,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.45,
   "text": "연구에 따르면 국내 기업의 생성형 AI 도입률은 5.8%에 그칩니다.",
   "proposed": "",
   "current": "",
   "reason": "제시된 근거에는 국내 기업의 생성형 AI 도입률이 5.8%임을 확인하는 통계가 없습니다. E7·E9의 수치는 AI 전반의 도입률로 생성형 AI 도입률과 직접 비교할 수 없어 현재 값의 변경도 확인할 수 없습니다.",
   "evidence": [
    {
     "title": "국내 기업 AI 도입률 58%, 1년 새 10%포인트 상승… 문제는 확장",
     "host": "platum.kr",
     "url": "https://platum.kr/archives/294497",
     "date": null,
     "grade": "D",
     "knowledge": false
    },
    {
     "title": "기업 AI 도입 현황, 국내 기업 10곳 중 4곳 활용… 생산성 진짜 올라갈까?",
     "host": "m.blog.naver.com",
     "url": "https://m.blog.naver.com/fuzewire/224371847722",
     "date": "2026-08-08",
     "grade": "D",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-08",
   "type": "URL",
   "page": 15,
   "verdict": "CHANGED",
   "kind": "replaced",
   "conf": 0.95,
   "text": "https://www.bok.or.kr/archive/2024/fin-ai-lecture-2024.pdf",
   "proposed": "링크를 현행 주소로 교체하거나 삭제",
   "current": "HTTP 404 (링크 사망)",
   "reason": "두 번 모두 404 응답 — 페이지가 삭제·이전됨",
   "evidence": [
    {
     "title": "HTTP 상태 확인: 404 → 404",
     "host": "bok.or.kr",
     "url": "https://www.bok.or.kr/archive/2024/fin-ai-lecture-2024.pdf",
     "date": "2026-11-24",
     "grade": "A",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-09",
   "type": "STAT",
   "page": 17,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.25,
   "text": "GPT-4o API 요금은 입력 100만 토큰당 5달러입니다.",
   "proposed": "",
   "current": "입력 100만 토큰당 2.50달러",
   "reason": "[CHANGED→UNVERIFIED] A등급 1개 또는 독립 출처 2개 이상 조건 미충족. LLM 사유: 발행일이 있는 E8은 gpt-4o-2024-08-06의 입력 요금을 100만 토큰당 2.50달러로 명시해 원문의 5달러와 다릅니다. 날짜가 없는 E6도 같은 입력 요금을 제시하지만, 검수 기준일의 공식 요금표 발췌에는 GPT-4o 요금이 없어 확신도에는 제한이 있습니다.",
   "evidence": [
    {
     "title": "GPT 4o by OpenAI — Pricing, Specs & API Access",
     "host": "inworld.ai",
     "url": "https://inworld.ai/models/openai-gpt-4o",
     "date": null,
     "grade": "D",
     "knowledge": false
    },
    {
     "title": "OpenAI once again lowers its prices for the latest model of GPT-4o",
     "host": "techzine.eu",
     "url": "https://www.techzine.eu/news/applications/123252/openai-once-again-lowers-its-prices-for-the-latest-model-of-gpt-4o/",
     "date": "2024-08-07",
     "grade": "D",
     "knowledge": false
    }
   ]
  },
  {
   "id": "C-10",
   "type": "LAW",
   "page": 19,
   "verdict": "UNVERIFIED",
   "kind": null,
   "conf": 0.59,
   "text": "인공지능 기본법은 2026년 1월에 시행될 예정입니다.",
   "proposed": "",
   "current": "",
   "reason": "E6은 시행일을 2026년 1월 22일로 명시하고 E4는 시행을 언급하지만, 둘 다 발행일이 없어 CHANGED의 주된 근거로 사용할 수 없습니다. 날짜가 있는 E1의 발췌는 법의 목적만 제시하므로, 제공된 근거만으로 시행 완료를 확정하기 어렵습니다.",
   "evidence": [
    {
     "title": "인공지능 발전과 신뢰 기반 조성 등에 관한 기본법 (약칭",
     "host": "law.go.kr",
     "url": "https://www.law.go.kr/lsInfoP.do?lsiSeq=268543",
     "date": "2026-01-22",
     "grade": "A",
     "knowledge": false
    },
    {
     "title": "인공지능(AI) 관련 최신 동향 - Kim & Chang",
     "host": "kimchang.com",
     "url": "https://www.kimchang.com/ko/insights/detail.kc?sch_section=4&idx=34353",
     "date": null,
     "grade": "C",
     "knowledge": false
    }
   ]
  }
 ],
 "stream": [
  {
   "k": "info",
   "m": "Liner 잔액 확인: 199870709 (prepaid)"
  },
  {
   "k": "stage",
   "m": "S1 파싱·청킹"
  },
  {
   "k": "info",
   "m": "블록 22개 · 24쪽 · 표 1개"
  },
  {
   "k": "stage",
   "m": "S2 검증 대상 추출·분류"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · claim 추출 1 · live · 누적 $0.0162"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · claim 추출 2 · live · 누적 $0.0183"
  },
  {
   "k": "claims",
   "m": "검증 대상 10건 (문서 기준일 2024-06)"
  },
  {
   "k": "stage",
   "m": "S3 교차 검증·판정"
  },
  {
   "k": "call",
   "m": "Search web · \"Claude 최신 버전 2026\" · 8 results · ee552cd5-54e · cache · 누적 $0.0183"
  },
  {
   "k": "call",
   "m": "Search web · \"OpenAI GPT 최신 버전 2026\" · 8 results · 45ba4d57-36f · cache · 누적 $0.0183"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-02 · live · 누적 $0.0231"
  },
  {
   "k": "verdict",
   "m": "C-02 UNVERIFIED (0.59) 코딩 벤치마크에서는 Claude 3.5 Sonnet이 1위를 차지하고 있"
  },
  {
   "k": "call",
   "m": "Search web · \"\"전자금융거래법\" 현행 개정 시행일\" · 8 results · 680e9ea3-f3d · cache · 누적 $0.0231"
  },
  {
   "k": "call",
   "m": "Search web · \"\"개인정보보호위원회 생성형 AI 가이드라인\" 현행 개정 시행일\" · 8 results · ceb72386-43b · live · 누적 $0.0241"
  },
  {
   "k": "call",
   "m": "Search web · \"기준금리 한국은행 최신 발표\" · 8 results · 7b82a427-408 · live · 누적 $0.0251"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-05 · live · 누적 $0.0309"
  },
  {
   "k": "verdict",
   "m": "C-05 UNVERIFIED (0.59) 전자금융거래법 개정안은 2024년 9월 15일부터 시행됩니다."
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-01 · live · 누적 $0.0388"
  },
  {
   "k": "verdict",
   "m": "C-01 CHANGED (0.90) 현재 OpenAI의 최신 최상위 모델은 GPT-4 Turbo(128K 컨"
  },
  {
   "k": "call",
   "m": "Search scholar · \"국내 기업 생성형 AI 도입률 최신 발표\" · 5 results · f14ed7b3-af4 · cache · 누적 $0.0388"
  },
  {
   "k": "call",
   "m": "Search web · \"국내 기업 생성형 AI 도입률 최신 발표\" · 8 results · 4e18fe1c-d59 · cache · 누적 $0.0388"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-04 · live · 누적 $0.0448"
  },
  {
   "k": "verdict",
   "m": "C-04 UNVERIFIED (0.59) 개인정보보호위원회의 생성형 AI 가이드라인은 2023년 8월에 발표되었습"
  },
  {
   "k": "call",
   "m": "Search web +knowledge · \"South Korea central bank policy rate\" · 1 results · 481caaef-764 · live · 누적 $0.0468"
  },
  {
   "k": "verdict",
   "m": "C-08 CHANGED (0.95) https://www.bok.or.kr/archive/2024/fin-a"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-07 · live · 누적 $0.0544"
  },
  {
   "k": "verdict",
   "m": "C-07 UNVERIFIED (0.45) 연구에 따르면 국내 기업의 생성형 AI 도입률은 5.8%에 그칩니다."
  },
  {
   "k": "call",
   "m": "Search web · \"\"인공지능 기본법\" 현행 개정 시행일\" · 8 results · a9bc86fa-454 · cache · 누적 $0.0544"
  },
  {
   "k": "call",
   "m": "Search web · \"\"데이터 3법\" 현행 개정 시행일\" · 8 results · 243e2113-c7e · live · 누적 $0.0554"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-03 · live · 누적 $0.0611"
  },
  {
   "k": "verdict",
   "m": "C-03 CHANGED (0.95) 한국은행 기준금리는 3.50%입니다."
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-06 · live · 누적 $0.0671"
  },
  {
   "k": "verdict",
   "m": "C-06 UNVERIFIED (0.50) 데이터 3법 개정안은 2020년 8월 5일부터 시행되었습니다."
  },
  {
   "k": "call",
   "m": "Search web · \"GPT-4o API 입력 100만 토큰 요금 OpenAI 최신 발표\" · 8 results · e13c2daf-627 · live · 누적 $0.0681"
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-10 · live · 누적 $0.0752"
  },
  {
   "k": "verdict",
   "m": "C-10 UNVERIFIED (0.59) 인공지능 기본법은 2026년 1월에 시행될 예정입니다."
  },
  {
   "k": "call",
   "m": "Router gpt-6.1-sol · 판정 C-09 · live · 누적 $0.0818"
  },
  {
   "k": "verdict",
   "m": "C-09 UNVERIFIED (0.25) GPT-4o API 요금은 입력 100만 토큰당 5달러입니다."
  },
  {
   "k": "stage",
   "m": "S4 리포트 생성"
  },
  {
   "k": "done",
   "m": "완료: 변경 3 · 유효 0 · 확인불가 7 · 51초 · $0.0818"
  }
 ],
 "knowledge": {
  "claim_id": "C-03",
  "title": "[Liner Premium Data] South Korea Interest Rate — Bank for International Settlements",
  "asof": "2026-10-01",
  "columns": [
   "Timestamp",
   "Interest Rate (Percent) - South Korea"
  ],
  "rows": [
   [
    "2024-05",
    "3.5"
   ],
   [
    "2024-06",
    "3.5"
   ],
   [
    "2024-07",
    "3.5"
   ],
   [
    "2024-08",
    "3.5"
   ],
   [
    "2024-09",
    "3.5"
   ],
   [
    "2024-10",
    "3.25"
   ],
   [
    "2024-11",
    "3.0"
   ],
   [
    "2024-12",
    "3.0"
   ],
   [
    "2025-01",
    "3.0"
   ],
   [
    "2025-02",
    "2.75"
   ],
   [
    "2025-03",
    "2.75"
   ],
   [
    "2025-04",
    "2.75"
   ],
   [
    "2025-05",
    "2.5"
   ],
   [
    "2025-06",
    "2.5"
   ],
   [
    "2025-07",
    "2.5"
   ],
   [
    "2025-08",
    "2.5"
   ],
   [
    "2025-09",
    "2.5"
   ],
   [
    "2025-10",
    "2.5"
   ],
   [
    "2025-11",
    "2.5"
   ],
   [
    "2025-12",
    "2.5"
   ],
   [
    "2026-01",
    "2.5"
   ],
   [
    "2026-02",
    "2.5"
   ],
   [
    "2026-03",
    "2.5"
   ],
   [
    "2026-04",
    "2.5"
   ],
   [
    "2026-05",
    "2.5"
   ],
   [
    "2026-06",
    "2.5"
   ],
   [
    "2026-07",
    "2.75"
   ],
   [
    "2026-08",
    "3.0"
   ],
   [
    "2026-09",
    "3.0"
   ],
   [
    "2026-10",
    "3.0"
   ]
  ]
 }
};
