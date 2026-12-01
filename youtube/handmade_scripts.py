"""
youtube/handmade_scripts.py
Scripts written by hand in ChatGPT, for days the OpenAI API can't be used
(for example, the account is out of credits).

Drop one file per channel at youtube/handmade_scripts/<channel>.json:

    {
      "for_date": "2026-12-01",              # Central day it is for; ignored on any other day
      "topic": "...",                        # replaces today's topic pick
      "video_format_style": "the_math",      # optional, logged like the generated runs
      "title_a": "...", "title_b": "...",
      "on_screen_hook": "...", "description": "...",
      "script": "...", "tags": [...], "broll_queries": [...]
    }

The pipeline then skips research and the OpenAI script call for that channel
and builds the Short from this script. Everything after the script (voice,
footage, render, upload) is unchanged. A file for another day is ignored, so a
leftover file can never post an old script twice.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from locale_us import find_non_us_markers

HANDMADE_DIR = Path(__file__).parent / "handmade_scripts"
REQUIRED_KEYS = ("topic", "title_a", "title_b", "description", "script", "tags", "broll_queries")

try:
    from zoneinfo import ZoneInfo

    _CENTRAL = ZoneInfo("America/Chicago")
except Exception:  # noqa: BLE001  (no tz database: fixed CST offset)
    _CENTRAL = timezone(timedelta(hours=-6))


def central_today(now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(_CENTRAL).date()


def load_for_today(channel: str, now: datetime | None = None, directory: Path = HANDMADE_DIR) -> dict[str, Any] | None:
    """Today's hand-written script for this channel, or None.

    Raises ValueError for a file meant for today that is incomplete or not
    US-only, so a broken hand-off fails loudly instead of posting.
    """
    path = directory / f"{channel}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    if str(data.get("for_date", "")) != central_today(now).isoformat():
        print(f"[handmade_scripts] {path.name} is for {data.get('for_date')!r}, not today; ignoring it.")
        return None
    missing = [k for k in REQUIRED_KEYS if not data.get(k)]
    if missing:
        raise ValueError(f"{path.name} is missing: {', '.join(missing)}")
    markers = find_non_us_markers(data)
    if markers:
        raise ValueError(f"{path.name} has non-US content: {', '.join(markers)}")
    return data


def as_script_data(handmade: dict[str, Any]) -> dict[str, Any]:
    """Shape a hand-written script like generate_script()'s result."""
    result = {k: handmade[k] for k in ("title_a", "title_b", "description", "script", "tags", "broll_queries")}
    if str(handmade.get("on_screen_hook") or "").strip():
        result["on_screen_hook"] = str(handmade["on_screen_hook"]).strip()
    result["affiliate"] = {}
    result["video_format"] = "short"
    result["word_count"] = len(str(result["script"]).split())
    return result
