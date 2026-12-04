"""환경변수·상수·비용 단가.

API 키는 코드에 적지 않는다. `.env` 또는 OS 환경변수에서만 읽는다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_REPO = (ROOT / "pyproject.toml").exists()
RES = ROOT if IN_REPO else Path(__file__).resolve().parent / "_bundle"  # 샘플·웹 화면·기록 (읽기 전용)
HOME = ROOT if IN_REPO else Path.home() / ".verify_exe"                 # .env·캐시·웹 화면 결과
ENV_FILE = HOME / ".env"
SAMPLE = RES / "samples" / "mock_lecture_2024.md"
UI_APP = RES / "ui" / "streamlit_app.py"

# 동봉한 실측 응답 — --offline-cache 는 이 기록을 그날 기준일로 재현한다(프롬프트에 기준일이 들어가 캐시 키가 된다)
RECORDED_CACHE = RES / "examples" / "cache"
RECORDED_AS_OF = "2026-12-04"

# ── Liner API 실측 단가 (2026-11-16 실호출, GET /credits/usage 대조) ─────────
# 1 크레딧 = $0.000001
PRICE_SEARCH_WEB = 0.001          # include_knowledge:false  → $1 / 1,000건
PRICE_SEARCH_WEB_PREMIUM = 0.002  # include_knowledge:true   → $2 / 1,000건
PRICE_SEARCH_SCHOLAR = 0.0003     # $0.30 / 1,000건
# Router 는 실제 응답 모델 기준 토큰 과금. 응답 model 별 단가(USD / 1M tokens).
ROUTER_TOKEN_PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.0, 5.0),
    "gpt-6.1-sol": (2.0, 10.0),
}
ROUTER_DEFAULT_PRICE = (1.0, 5.0)  # 모르는 모델은 보수적으로 terra 단가로 추정
KRW_PER_USD = 1334.0               # 2026-11-16 Liner Premium Data(Xignite) 기준

SCHOLAR_MAX_RPS = 2                # Scholar 2 req/s, Web Search 는 초당 제한 없음(공정 사용)


def load_dotenv(path: Path | None = None) -> None:
    """의존성 없이 .env 를 읽는다. 이미 설정된 OS 환경변수는 덮어쓰지 않는다."""
    path = path or ENV_FILE
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.split(" #", 1)[0].strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


@dataclass
class Settings:
    api_key: str = ""
    base_url: str = "https://platform.liner.com/api/v1"
    model: str = "liner-gpt-router-1.0"
    routing: str = "balanced"
    cache_dir: Path = field(default_factory=lambda: HOME / ".cache")

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        return cls(
            api_key=os.environ.get("LINER_API_KEY", "").strip(),
            base_url=os.environ.get("LINER_BASE_URL", cls.base_url).rstrip("/"),
            model=os.environ.get("LINER_MODEL", cls.model),
            routing=os.environ.get("LINER_ROUTING", cls.routing),
        )


MISSING_KEY_MESSAGE = f"LINER_API_KEY is not set — {ENV_FILE} 파일에 LINER_API_KEY=키 를 넣어 주세요"
