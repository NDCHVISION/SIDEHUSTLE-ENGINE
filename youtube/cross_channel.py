"""
youtube/cross_channel.py

Cross-channel duplicate check for the daily Shorts.

The rotation experiment posts the same topic on Finance, Tech and Luxury on
purpose. That is fine as long as each channel gets its own script. YouTube's
inauthentic-content rule (July 2025) withholds pay from mass-produced or
repetitive videos, and a monetization reviewer who finds near-identical
scripts across one owner's channels sees exactly that pattern
(docs/channel_reviews/2026-12-13_creator_video_review.md, item 2).

This module compares a new Short's script with every Short logged in the
last WINDOW_DAYS days on any channel (pipeline_log.jsonl). The polish gate
holds the new Short (private, waits for review) when:
  * its script shares SCRIPT_OVERLAP or more of its 5-word runs with an
    earlier script, or
  * (older log rows that only kept the opening line) its opening line is
    OPENING_OVERLAP or more the same as an earlier opening line.

Same-channel repeats of a topic or title are already held by
channel_catalog.published_before; this check is about the words themselves,
on every channel.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
PIPELINE_LOG = ROOT / "pipeline_log.jsonl"

WINDOW_DAYS = 30
SCRIPT_OVERLAP = 0.30    # share of 5-word runs in common (Jaccard)
OPENING_OVERLAP = 0.60   # share of 3-word runs in common (Jaccard)
COUNTED_STATUSES = {"success", "held_for_review"}

_WORD = re.compile(r"[a-z0-9$%']+")


def _words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def shingles(text: str, n: int) -> set[tuple[str, ...]]:
    w = _words(text)
    if len(w) < n:
        return {tuple(w)} if w else set()
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def overlap(a: str, b: str, n: int) -> float:
    sa, sb = shingles(a, n), shingles(b, n)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _parse_ts(value: Any) -> datetime | None:
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def recent_entries(rows: Iterable[dict[str, Any]] | None = None,
                   now: datetime | None = None,
                   days: int = WINDOW_DAYS) -> list[dict[str, Any]]:
    """Logged Shorts from the last `days` days, every channel."""
    if rows is None:
        rows = []
        if PIPELINE_LOG.exists():
            for line in PIPELINE_LOG.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    out = []
    for r in rows:
        if r.get("status") not in COUNTED_STATUSES:
            continue
        ts = _parse_ts(r.get("timestamp"))
        if ts is None or ts < cutoff:
            continue
        out.append(r)
    return out


def near_duplicates(script: str, opening_line: str,
                    entries: Iterable[dict[str, Any]]) -> list[str]:
    """Human-readable matches, closest first (empty list = clear)."""
    found: list[tuple[float, str]] = []
    for e in entries:
        where = f"{e.get('youtube_video_id') or e.get('topic') or '?'} on {str(e.get('upload_channel') or e.get('channel') or '?').upper()}"
        if e.get("script"):
            score = overlap(script, e["script"], 5)
            if score >= SCRIPT_OVERLAP:
                found.append((score, f"script {score:.0%} the same as {where}"))
        elif opening_line and e.get("opening_line"):
            score = overlap(opening_line, e["opening_line"], 3)
            if score >= OPENING_OVERLAP:
                found.append((score, f"opening line {score:.0%} the same as {where}"))
    found.sort(key=lambda x: -x[0])
    return [msg for _, msg in found]


def check(script: str, opening_line: str = "",
          rows: Iterable[dict[str, Any]] | None = None,
          now: datetime | None = None) -> list[str]:
    return near_duplicates(script, opening_line, recent_entries(rows, now))
