"""Liner API 클라이언트 — 검색(Web·Scholar) / 라우터(Chat Completions) / 캐시 / 재시도 / 비용 원장.

Liner API 사용 지점은 모두 이 파일에 모여 있다 (README '사용 지점 표' 참고).
  - POST /tools/search/web       : Claim 별 웹 근거 수집 (+ knowledge 정형 표)
  - POST /tools/search/scholar   : 연구·통계 인용 Claim 의 학술 근거
  - POST /chat/completions       : Claim 추출 · 판정 · 수정안 (liner-gpt-router)
  - GET  /credits/balance        : 실행 전 잔액 확인 (무료)
"""
from __future__ import annotations

import hashlib
import json
import random
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from . import config


class LinerError(RuntimeError):
    def __init__(self, status: int, code: str, message: str, retryable: bool):
        super().__init__(f"[{status} {code}] {message}")
        self.status, self.code, self.retryable = status, code, retryable


class LinerAuthError(LinerError):
    """401 — 즉시 중단."""


class LinerCreditError(LinerError):
    """402 — 즉시 중단, 지금까지 결과는 저장."""


@dataclass
class CallRecord:
    t: float
    endpoint: str
    api_type: str
    request_id: str
    detail: str
    n_results: int
    cost_usd: float
    cached: bool
    model: str = ""


@dataclass
class Ledger:
    records: list[CallRecord] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def add(self, rec: CallRecord) -> None:
        with self.lock:
            self.records.append(rec)

    @property
    def cost_usd(self) -> float:
        return round(sum(r.cost_usd for r in self.records), 6)

    @property
    def live_calls(self) -> int:
        return sum(1 for r in self.records if not r.cached)


def clamp_max_results(n: int) -> int:
    # API 가 99 같은 범위 초과값에도 200 을 주므로(실측) 클라이언트에서 1~20 으로 자른다.
    return min(max(1, int(n)), 20)


class LinerClient:
    def __init__(
        self,
        settings: config.Settings,
        *,
        transport: Optional[httpx.BaseTransport] = None,
        offline_cache: bool = False,
        on_call: Optional[Callable[[CallRecord, float], None]] = None,
        cache_ttl_sec: int = 7 * 24 * 3600,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if not settings.api_key and not offline_cache:
            raise LinerAuthError(0, "NO_KEY", config.MISSING_KEY_MESSAGE, False)
        self.s = settings
        self.offline_cache = offline_cache
        self.on_call = on_call
        self.ttl = cache_ttl_sec
        self.sleep = sleep
        self.ledger = Ledger()
        self.http = httpx.Client(base_url=settings.base_url, timeout=60.0, transport=transport)
        self._scholar_sem = threading.Semaphore(config.SCHOLAR_MAX_RPS)
        self._scholar_lock = threading.Lock()
        self._scholar_last: list[float] = []

    # ── 캐시 ──────────────────────────────────────────────────────────────
    def _cache_path(self, kind: str, key: dict) -> Path:
        h = hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
        return self.s.cache_dir / kind / f"{h}.json"

    def _cache_get(self, kind: str, key: dict) -> Optional[dict]:
        p = self._cache_path(kind, key)
        if not p.exists() and self.offline_cache:
            p = config.RECORDED_CACHE / kind / p.name
        if not p.exists():
            return None
        if not self.offline_cache and time.time() - p.stat().st_mtime > self.ttl:
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def _cache_put(self, kind: str, key: dict, data: dict) -> None:
        p = self._cache_path(kind, key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    def check_url(self, url: str, checker: Callable) -> tuple[Optional[int], str]:
        """링크 상태를 확인하고 기록한다. 오프라인 재현에서는 인터넷에 접속하지 않고 기록만 읽는다."""
        if self.offline_cache:
            rec = self._cache_get("url", {"url": url})
            return (rec["status"], rec["detail"]) if rec else (None, "오프라인 — 저장된 링크 확인 기록 없음")
        status, detail = checker(url)
        self._cache_put("url", {"url": url}, {"status": status, "detail": detail})
        return status, detail

    # ── HTTP + 재시도 ────────────────────────────────────────────────────
    def _request(self, method: str, path: str, *, headers: dict, body: Optional[dict] = None) -> dict:
        attempts = 0
        while True:
            attempts += 1
            try:
                resp = self.http.request(method, path, headers=headers, json=body)
            except httpx.TransportError as exc:
                if attempts <= 3:
                    self.sleep(min(8.0, 2 ** attempts) + random.random())
                    continue
                raise LinerError(0, "NETWORK", str(exc), False) from exc
            if resp.status_code < 400:
                return resp.json()

            try:
                err = resp.json().get("error", {})
            except ValueError:
                err = {}
            code = str(err.get("code", resp.status_code))
            msg = str(err.get("message", resp.text[:200]))
            # 상태 코드가 아니라 retryable 로 재시도 여부를 판단한다(같은 502 도 거부일 수 있음).
            retryable = bool(err.get("retryable", resp.status_code == 429))
            if resp.status_code == 401:
                raise LinerAuthError(401, code, msg, False)
            if resp.status_code == 402:
                raise LinerCreditError(402, code, msg, False)
            if retryable and attempts <= 3:
                retry_after = resp.headers.get("Retry-After")
                wait = float(retry_after) if retry_after else min(8.0, 2 ** attempts)
                self.sleep(wait + random.random() * 0.5)
                continue
            raise LinerError(resp.status_code, code, msg, retryable)

    def _search_headers(self) -> dict:
        return {"x-api-key": self.s.api_key, "Content-Type": "application/json"}

    def _router_headers(self) -> dict:
        return {"Authorization": f"Bearer {self.s.api_key}", "Content-Type": "application/json"}

    def _record(self, rec: CallRecord) -> None:
        self.ledger.add(rec)
        if self.on_call:
            self.on_call(rec, self.ledger.cost_usd)

    def _offline_miss(self, what: str) -> LinerError:
        return LinerError(0, "CACHE_MISS", f"--offline-cache 모드인데 캐시가 없음: {what}", False)

    # ── 검색 ──────────────────────────────────────────────────────────────
    def search_web(
        self,
        query: str,
        *,
        lang: Optional[str] = "ko",
        max_results: int = 8,
        include_knowledge: bool = False,
        date_range: Optional[str] = None,
        country_code: Optional[str] = None,
    ) -> dict:
        body: dict[str, Any] = {
            "query": query,
            "max_results": clamp_max_results(max_results),
            # snake_case 로 명시해야 Premium Data 가 꺼진다(카멜케이스는 무시되고 $2 과금 — 실측).
            "include_knowledge": bool(include_knowledge),
        }
        if lang:
            body["lang"] = lang
        if date_range:
            body["date_range"] = date_range
        if country_code:
            body["country_code"] = country_code
        api_type = "search_web_premium" if include_knowledge else "search_web"
        price = config.PRICE_SEARCH_WEB_PREMIUM if include_knowledge else config.PRICE_SEARCH_WEB
        return self._search("/tools/search/web", "web", api_type, price, body)

    def search_scholar(self, query: str, *, lang: str = "ko", max_results: int = 5,
                       date_range: Optional[str] = None) -> dict:
        body: dict[str, Any] = {"query": query, "lang": lang, "max_results": clamp_max_results(max_results)}
        if date_range:
            body["date_range"] = date_range
        return self._search("/tools/search/scholar", "scholar", "search_scholar",
                            config.PRICE_SEARCH_SCHOLAR, body)

    def _scholar_throttle(self) -> None:
        # 2 req/s : 최근 1초 안의 호출이 2건이면 기다린다.
        with self._scholar_lock:
            now = time.monotonic()
            self._scholar_last = [t for t in self._scholar_last if now - t < 1.0]
            if len(self._scholar_last) >= config.SCHOLAR_MAX_RPS:
                self.sleep(1.0 - (now - self._scholar_last[0]) + 0.05)
            self._scholar_last.append(time.monotonic())

    def _search(self, path: str, kind: str, api_type: str, price: float, body: dict) -> dict:
        cached = self._cache_get(kind, body)
        if cached is not None:
            self._record(CallRecord(time.time(), path, api_type, cached.get("requestId", ""),
                                    body["query"], len(cached.get("results", [])), 0.0, True))
            return cached
        if self.offline_cache:
            raise self._offline_miss(f"{path} {body['query']}")
        if kind == "scholar":
            with self._scholar_sem:
                self._scholar_throttle()
                data = self._request("POST", path, headers=self._search_headers(), body=body)
        else:
            data = self._request("POST", path, headers=self._search_headers(), body=body)
        self._cache_put(kind, body, data)
        self._record(CallRecord(time.time(), path, api_type, data.get("requestId", ""),
                                body["query"], len(data.get("results", [])), price, False))
        return data

    # ── 라우터 ────────────────────────────────────────────────────────────
    def chat_json(self, system: str, user: str, *, purpose: str) -> dict:
        body = {
            "model": self.s.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        # routing_strategy 는 liner-*-router 모델에만 허용된다(Gateway 직접 모델은 400 — 실측).
        if "router" in self.s.model:
            body["routing_strategy"] = self.s.routing
        cached = self._cache_get("chat", body)
        if cached is None:
            if self.offline_cache:
                raise self._offline_miss(f"/chat/completions ({purpose})")
            data = self._request("POST", "/chat/completions", headers=self._router_headers(), body=body)
            self._cache_put("chat", body, data)
            usage = data.get("usage") or {}
            model = data.get("model", "")
            pin, pout = config.ROUTER_TOKEN_PRICES.get(model.split("/")[-1], config.ROUTER_DEFAULT_PRICE)
            cost = (usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout) / 1e6
            self._record(CallRecord(time.time(), "/chat/completions", "liner_model", data.get("id", ""),
                                    purpose, 0, round(cost, 6), False, model))
        else:
            data = cached
            self._record(CallRecord(time.time(), "/chat/completions", "liner_model", data.get("id", ""),
                                    purpose, 0, 0.0, True, data.get("model", "")))
        content = data["choices"][0]["message"]["content"]
        return parse_json_content(content)

    # ── 잔액 (무료) ───────────────────────────────────────────────────────
    def balance(self) -> Optional[dict]:
        if self.offline_cache:
            return None
        try:
            return self._request("GET", "/credits/balance", headers=self._search_headers())
        except LinerError as exc:
            if isinstance(exc, (LinerAuthError, LinerCreditError)):
                raise
            return None

    def close(self) -> None:
        self.http.close()


def parse_json_content(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("LLM 응답에서 JSON 을 찾지 못함")
    return json.loads(text[start:end + 1])
