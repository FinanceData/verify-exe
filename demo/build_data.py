"""실행 결과(outputs/<doc>/evidence.json + run.log)를 데모 영상 데이터(demo/data.js)로 바꾼다.

영상의 '실행 화면'·'결과'·'수정 제안' 장면은 이 데이터로만 그린다(정답 하드코딩 없음).
사용: uv run python demo/build_data.py outputs/mock_lecture_2024 [--source live|fixture]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--source", choices=["live", "fixture"], default="live")
    a = ap.parse_args()

    rep = json.loads((a.run_dir / "evidence.json").read_text(encoding="utf-8"))
    log = (a.run_dir / "run.log").read_text(encoding="utf-8").splitlines()

    stream: list[dict] = []
    for line in log:
        m = re.match(r"^\d\d:\d\d:\d\d \[(\w+)\] (.*)$", line)
        if m:
            kind, msg = m.groups()
            stream.append({"k": kind, "m": msg})

    claims = []
    knowledge = None
    for c in rep["claims"]:
        cited = [e for e in c["evidence"] if e["evidence_id"] in c.get("cited_evidence_ids", [])] or c["evidence"][:1]
        for e in c["evidence"]:
            if e.get("knowledge_used") and knowledge is None:
                rows = [r.split(" | ") for r in e["snippet"].splitlines() if " | " in r]
                knowledge = {"claim_id": c["claim_id"], "title": e["title"], "asof": e.get("published_date"),
                             "columns": rows[0], "rows": rows[1:]}
        claims.append({
            "id": c["claim_id"], "type": c["claim_type"], "page": c["page"], "verdict": c["verdict"],
            "kind": c.get("change_kind"), "conf": c["confidence"], "text": c["text"],
            "proposed": c.get("proposed_text", ""), "current": c.get("current_value", ""), "reason": c.get("reason", ""),
            "evidence": [{"title": e["title"], "host": e.get("hostname", ""), "url": e["url"], "date": e.get("published_date"),
                          "grade": e["grade"], "knowledge": e.get("knowledge_used", False)} for e in cited[:2]],
        })

    data = {"source": a.source, "doc": rep["doc"], "summary": rep["summary"], "claims": claims,
            "stream": stream, "knowledge": knowledge}
    out = HERE / "data.js"
    out.write_text("window.RUN = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    print(f"wrote {out} · claims={len(claims)} · stream={len(stream)} · source={a.source}")


if __name__ == "__main__":
    main()
