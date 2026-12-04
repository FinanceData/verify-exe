"""제출용 소스 zip 생성 — uv run python scripts/package.py → dist/verify-exe-source.zip

.env·가상환경·캐시·실행 산출물·영상 중간 파일은 빼고, .env 의 키 문자열이 어떤 파일에도 없을 때만 만든다.
"""
from __future__ import annotations

import fnmatch
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "verify-exe-source.zip"
EXCLUDE_DIRS = {".venv", ".cache", "__pycache__", ".pytest_cache", "outputs", "dist", ".git", "audio", "qa", "frames",
                "node_modules", "voice_samples", "voice_samples_r3"}
EXCLUDE_GLOBS = [".env", "outputs_*", ".cache_*", "_video.mp4", "_narration.wav", "forbidden_terms.txt", "*.pyc",
                 "render.log", "_job.json", "_tts.ps1"]


def secret() -> str:
    env = ROOT / ".env"
    if not env.exists():
        return ""
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("LINER_API_KEY="):
            return line.split("=", 1)[1].split(" #")[0].strip()
    return ""


def main() -> int:
    key = secret()
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = Path(dirpath).relative_to(ROOT)
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS and not any(fnmatch.fnmatch(d, g) for g in EXCLUDE_GLOBS)]
        for f in filenames:
            if any(fnmatch.fnmatch(f, g) for g in EXCLUDE_GLOBS):
                continue
            files.append(rel_dir / f)
    leaks = []
    if key:
        for f in files:
            try:
                if key in (ROOT / f).read_text(encoding="utf-8", errors="ignore"):
                    leaks.append(str(f))
            except OSError:
                pass
    if leaks:
        print("API 키가 들어 있는 파일이 있어 중단합니다:", leaks)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(files):
            z.write(ROOT / f, Path("verify-exe") / f)
    print(f"wrote {OUT} · {len(files)} files · {OUT.stat().st_size / 1024:.0f} KB · key scan {'OK' if key else 'skipped (no .env)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
