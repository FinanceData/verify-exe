"""시연 문서 안전 점검 — 개인정보 패턴·금지어가 0건이어야 커밋/제출한다.

금지어(발주처명 등)는 저장소에 올리지 않도록 gitignore 된 scripts/forbidden_terms.txt 에 한 줄씩 적는다.
사용: uv run python scripts/check_samples.py [경로 ...]   (기본: samples/)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "전화번호": re.compile(r"\b01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}\b|\b0\d{1,2}-\d{3,4}-\d{4}\b"),
    "이메일": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "주민등록번호": re.compile(r"\b\d{6}-?[1-4]\d{6}\b"),
    "카드번호": re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    "API 키 모양": re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|liner_[A-Za-z0-9_-]{16,})"),
}


def main(argv: list[str]) -> int:
    targets = [Path(a) for a in argv] or [ROOT / "samples"]
    terms_file = ROOT / "scripts" / "forbidden_terms.txt"
    terms = [t.strip() for t in terms_file.read_text(encoding="utf-8").splitlines()
             if t.strip() and not t.startswith("#")] if terms_file.exists() else []
    hits = 0
    for target in targets:
        files = [target] if target.is_file() else [p for p in target.rglob("*") if p.suffix in (".md", ".txt")]
        for f in files:
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                for name, pat in PATTERNS.items():
                    if pat.search(line):
                        print(f"[{name}] {f.name}:{n}: {line.strip()[:80]}")
                        hits += 1
                for t in terms:
                    if t in line:
                        print(f"[금지어] {f.name}:{n}: '{t}'")
                        hits += 1
    print(f"점검 결과: {hits}건 (금지어 목록 {len(terms)}개 사용)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
