"""
youtube/opening_report.py
Which Short opening holds people: the moving 3D object or the headline over the first shot?

The pipeline switches between them every two days (from Dec 24, 2026) and logs which one ran as
`render.opening`. This joins that to the 7-day views the A/B tester records. Compare within
a channel only; the channels' normal views differ.

    python youtube/opening_report.py
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).parent.parent
ENOUGH = 8                       # Shorts per side before a channel's result means much


def rows(log: Path = ROOT / "pipeline_log.jsonl", tests: Path = ROOT / "pending_ab_tests.json") -> list[dict]:
    week = {e.get("video_id"): e.get("views_7d") for e in json.loads(tests.read_text(encoding="utf-8"))}
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        opening = (e.get("render") or {}).get("opening")
        if opening in ("object", "footage") and e.get("video_id"):
            out.append({"channel": e.get("channel"), "opening": opening, "views_7d": week.get(e["video_id"])})
    return out


def report(data: list[dict]) -> str:
    lines = ["| Channel | 3D object: median 7-day views | Footage: median 7-day views | Read |", "| --- | --- | --- | --- |"]
    for ch in ("finance", "tech", "luxury"):
        side = {o: [r["views_7d"] for r in data if r["channel"] == ch and r["opening"] == o and r["views_7d"] is not None]
                for o in ("object", "footage")}
        cell = {o: f"{statistics.median(v):.0f} (n={len(v)})" if v else "none yet" for o, v in side.items()}
        if min(len(v) for v in side.values()) < ENOUGH:
            read = f"too early, needs {ENOUGH} each"
        else:
            a, b = (statistics.median(side[o]) for o in ("object", "footage"))
            read = "object leads" if a >= b * 1.25 else "footage leads" if b >= a * 1.25 else "no clear difference"
        lines.append(f"| {ch} | {cell['object']} | {cell['footage']} | {read} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(rows()))
