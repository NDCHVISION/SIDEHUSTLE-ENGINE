"""
youtube/experiment_report.py
Results of the cross-channel topic rotation (youtube/experiment.yaml).

Views come from pending_ab_tests.json, recorded when the A/B tester evaluates
each Short (about a day after upload), so every Short is measured at a
similar age.

    python youtube/experiment_report.py            # print the table
    python youtube/experiment_report.py --write    # also save to docs/channel_reviews/
"""

from __future__ import annotations

import argparse
import json
import statistics
from datetime import date, timedelta
from pathlib import Path

from rotation import load_experiment

ROOT = Path(__file__).parent.parent
PENDING = ROOT / "pending_ab_tests.json"
REVIEWS = ROOT / "docs" / "channel_reviews"


def _rows(cfg: dict) -> list[dict]:
    start = date.fromisoformat(str(cfg["start_date"]))
    end = start + timedelta(days=int(cfg.get("days", 15)))
    out = []
    for e in json.loads(PENDING.read_text()):
        day = date.fromisoformat(str(e.get("uploaded_at", ""))[:10] or "1900-01-01")
        if start <= day < end:
            out.append({
                "niche": e["channel"],
                "posted_to": e.get("upload_channel") or e["channel"],
                "views": e.get("views") if e.get("evaluated") else None,
                "views_7d": e.get("views_7d"),
            })
    return out


def _cell(views: list[int]) -> str:
    if not views:
        return "–"
    return f"{statistics.median(views):.0f} (n={len(views)})"


def _table(rows: list[dict], order: list[str], key: str) -> list[str]:
    measured = [r for r in rows if r[key] is not None]
    lines = [
        "| Topic ↓ / Posted to → | " + " | ".join(order) + " | all channels |",
        "|---|" + "---|" * (len(order) + 1),
    ]
    for niche in order:
        cells = [_cell([r[key] for r in measured if r["niche"] == niche and r["posted_to"] == ch]) for ch in order]
        cells.append(_cell([r[key] for r in measured if r["niche"] == niche]))
        lines.append(f"| **{niche}** | " + " | ".join(cells) + " |")
    totals = [_cell([r[key] for r in measured if r["posted_to"] == ch]) for ch in order]
    lines.append("| **all topics** | " + " | ".join(totals) + f" | {_cell([r[key] for r in measured])} |")
    return lines


def build_report() -> str:
    cfg = load_experiment()
    order = [str(c).lower() for c in cfg.get("order", ["finance", "tech", "luxury"])]
    rows = _rows(cfg)
    measured = [r for r in rows if r["views"] is not None]
    week = [r for r in rows if r["views_7d"] is not None]

    lines = [
        f"# Topic rotation results ({cfg.get('start_date')}, {cfg.get('days', 15)} days)",
        "",
        f"{len(rows)} Shorts posted. Median views per Short (count).",
        "",
        f"## Views at 7+ days ({len(week)} measured; age recorded per Short) — judge on this",
        "",
        *(_table(rows, order, "views_7d") if week else ["Not measured yet (needs Shorts 7+ days old)."]),
        "",
        f"## Day-1 views ({len(measured)} measured) — understates Shorts that pick up late",
        "",
        *_table(rows, order, "views"),
    ]
    lines += [
        "",
        "How to read it: a column that is high for every topic means the channel matters;",
        "a row that is high on every channel means the topic matters.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = build_report()
    print(report)
    if args.write:
        REVIEWS.mkdir(parents=True, exist_ok=True)
        path = REVIEWS / f"{date.today().isoformat()}_rotation_experiment.md"
        path.write_text(report + "\n", encoding="utf-8")
        print(f"\nSaved {path}")
