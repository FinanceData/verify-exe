"""내레이션 음성 엔진 — Liner Gateway 의 TTS·음성 모델로 장면 단위(문단)를 합성하고, 자막 경계를 소리에서 찾는다.

엔진 (환경변수 VOICE_ENGINE):
  liner_tts      POST /audio/speech        (VOICE_MODEL, VOICE, VOICE_STYLE → instructions)
  liner_gptaudio POST /chat/completions    (openai/gpt-audio 스트리밍, 대본을 그대로 읽게 지시)
  sapi           Windows 한국어 TTS(Heami) — 오프라인 대비용
모든 결과는 44.1 kHz mono 16-bit wav 로 맞춘다. 키는 .env 의 LINER_API_KEY 만 쓴다.
"""
from __future__ import annotations

import base64
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config  # noqa: E402

# 2026-11-25 음성 비교(12종, Gemini 3.1 Pro 청취 평가 3회 평균) 결과 1위: gemini-3.8-flash-tts · Charon + 아래 지시문.
# 지시문이 억양 점수를 4.7 → 7.0 으로 올렸다(같은 목소리, 지시문 없음 대비).
DEFAULT_STYLE = ("따뜻하고 자신감 있는 한국인 제품 발표자처럼, 핵심어는 살짝 힘주고, 문장 끝은 차분하게, "
                 "실제 사람처럼 자연스러운 호흡과 높낮이로 읽어 주세요.")


def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import glob
    hits = glob.glob(str(Path.home() / "AppData/Local/Microsoft/WinGet/Packages/*FFmpeg*/**/bin/ffmpeg.exe"), recursive=True)
    if not hits:
        raise SystemExit("ffmpeg 를 찾을 수 없습니다")
    return hits[0]


def _to_wav44(raw: bytes, dst: Path, pcm24k: bool = False) -> None:
    args = [ffmpeg_bin(), "-v", "error", "-y"]
    if pcm24k:
        args += ["-f", "s16le", "-ar", "24000", "-ac", "1"]
    args += ["-i", "pipe:0", "-ar", "44100", "-ac", "1", "-sample_fmt", "s16", str(dst)]
    subprocess.run(args, input=raw, check=True)


def wav_len(p: Path) -> float:
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


class Voice:
    def __init__(self) -> None:
        self.s = config.Settings.from_env()
        self.engine = os.environ.get("VOICE_ENGINE", "liner_tts")
        self.model = os.environ.get("VOICE_MODEL", "google/gemini-3.8-flash-tts")
        self.voice = os.environ.get("VOICE", "Charon")
        self.style = os.environ.get("VOICE_STYLE", DEFAULT_STYLE)
        self.http = httpx.Client(base_url=self.s.base_url, timeout=300,
                                 headers={"Authorization": f"Bearer {self.s.api_key}"})

    def label(self) -> str:
        if self.engine == "sapi":
            return "Windows SAPI Heami"
        return f"{self.model} · {self.voice}"

    # ── 합성 ───────────────────────────────────────────────────────────────
    def synth(self, text: str, dst: Path) -> None:
        if self.engine == "liner_gptaudio":
            return self._gptaudio(text, dst)
        if self.engine == "sapi":
            return self._sapi(text, dst)
        fmt = "pcm" if "gemini" in self.model else "mp3"
        body = {"model": self.model, "voice": self.voice, "input": text, "response_format": fmt}
        if self.style:
            body["instructions"] = self.style
        r = self.http.post("/audio/speech", json=body)
        if r.status_code == 400 and "instructions" in r.text:  # 스타일 지시를 안 받는 모델
            body.pop("instructions")
            r = self.http.post("/audio/speech", json=body)
        if r.status_code != 200 or len(r.content) < 2000:
            raise RuntimeError(f"TTS {r.status_code}: {r.text[:200]}")
        _to_wav44(r.content, dst, pcm24k=(fmt == "pcm"))

    def _gptaudio(self, text: str, dst: Path) -> None:
        system = ("You are a professional Korean voice actor. Read the user's Korean script aloud EXACTLY as written, "
                  "word for word, starting from the very first word. Do not add or omit anything. " + self.style)
        pcm = bytearray()
        with self.http.stream("POST", "/chat/completions", json={
                "model": self.model or "openai/gpt-audio", "stream": True, "modalities": ["text", "audio"],
                "audio": {"voice": self.voice, "format": "pcm16"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": text}]}) as r:
            if r.status_code != 200:
                raise RuntimeError(f"gpt-audio {r.status_code}: {r.read()[:200]!r}")
            for line in r.iter_lines():
                if not line.startswith("data:") or line.strip() == "data: [DONE]":
                    continue
                ev = json.loads(line[5:])
                if "error" in ev:
                    raise RuntimeError(str(ev["error"])[:200])
                for ch in ev.get("choices", []):
                    a = (ch.get("delta") or {}).get("audio") or {}
                    if a.get("data"):
                        pcm += base64.b64decode(a["data"])
        _to_wav44(bytes(pcm), dst, pcm24k=True)

    def _sapi(self, text: str, dst: Path) -> None:
        ps = ("Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "$s.SelectVoice('Microsoft Heami Desktop'); $s.Rate=1; $s.SetOutputToWaveFile($args[0]); "
              "$s.Speak([IO.File]::ReadAllText($args[1])); $s.Dispose()")
        tmp_txt = dst.with_suffix(".txt")
        tmp_wav = dst.with_suffix(".sapi.wav")
        tmp_txt.write_text(text, encoding="utf-8")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps, str(tmp_wav), str(tmp_txt)], check=True)
        _to_wav44(tmp_wav.read_bytes(), dst)
        tmp_txt.unlink()
        tmp_wav.unlink()

    # ── 검증: 받아쓰기로 대본과 대조 ─────────────────────────────────────────
    def transcribe(self, p: Path) -> str:
        r = self.http.post("/audio/transcriptions", data={"model": "elevenlabs/scribe-v2", "language": "ko"},
                           files={"file": (p.name, p.read_bytes())})
        r.raise_for_status()
        return r.json().get("text", "")


def similarity(a: str, b: str) -> float:
    """숫자·영문 표기 차이(이십오 ↔ 25, 에이아이 ↔ AI)를 줄이려고 한글 음절만 비교."""
    keep = lambda t: re.sub(r"[^가-힣]", "", t)  # noqa: E731
    return difflib.SequenceMatcher(None, keep(a), keep(b)).ratio()


def silences(p: Path, noise_db: int = -35, min_d: float = 0.18) -> list[tuple[float, float]]:
    r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(p), "-af", f"silencedetect=n={noise_db}dB:d={min_d}",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(starts, ends))


def sentence_spans(p: Path, sentences: list[str]) -> list[tuple[float, float]]:
    """N 문장 → 소리 구간 N개.

    문장 경계의 기대 위치는 음절 수 비례로 잡고, 실제 쉼(silence) 중에서 '기대 위치에 가깝고 길이가 긴' 것을
    시간 순서를 지키며 고른다(동적 계획법). 문장 안 쉼표 쉼은 보통 짧아서 덜 뽑힌다. 쉼이 모자라면 비례 분할.
    """
    total = wav_len(p)
    sil = silences(p)
    lead = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    tail = sil[-1][0] if sil and sil[-1][1] > total - 0.05 else total
    inner = [(a, b) for a, b in sil if a > lead + 0.3 and b < tail - 0.3]
    n = len(sentences)
    lens = [max(1, len(re.sub(r"[^가-힣0-9A-Za-z]", "", s))) for s in sentences]
    span = tail - lead
    expect, acc = [], 0
    for L in lens[:-1]:
        acc += L
        expect.append(lead + span * acc / sum(lens))
    if n == 1:
        return [(lead, tail)]
    if len(inner) >= n - 1:
        INF = float("inf")
        m = len(inner)

        def cost(k: int, j: int) -> float:
            a, b = inner[j]
            dist = abs((a + b) / 2 - expect[k]) / span           # 기대 위치에서 벗어난 정도 (0~1)
            return dist * 4 - min(b - a, 1.0)                     # 긴 쉼일수록 유리 (최대 1초까지)

        # dp[k][j]: k번째 경계를 j번째 쉼에 둘 때 최소 비용
        dp = [[INF] * m for _ in range(n - 1)]
        prev = [[-1] * m for _ in range(n - 1)]
        for j in range(m):
            dp[0][j] = cost(0, j)
        for k in range(1, n - 1):
            best, best_j = INF, -1
            for j in range(m):
                if j > 0 and dp[k - 1][j - 1] < best:
                    best, best_j = dp[k - 1][j - 1], j - 1
                if best < INF:
                    dp[k][j] = best + cost(k, j)
                    prev[k][j] = best_j
        j = min(range(m), key=lambda x: dp[n - 2][x])
        if dp[n - 2][j] < INF:
            picks = [j]
            for k in range(n - 2, 0, -1):
                j = prev[k][j]
                picks.append(j)
            cuts = [inner[x] for x in reversed(picks)]
            spans, cur = [], lead
            for a, b in cuts:
                spans.append((cur, a))
                cur = b
            spans.append((cur, tail))
            return spans
    spans, cur = [], lead
    for L in lens:
        d = span * L / sum(lens)
        spans.append((cur, cur + d))
        cur += d
    return spans
