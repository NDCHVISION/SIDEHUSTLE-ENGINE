"""
youtube/credits_check.py
Early warnings for the daily Shorts (cadence rule 3, Dec 28, 2026).

Two checks, both report-only. Neither stops a run or changes a video:

  * ElevenLabs characters left on the plan. Shorts failed on every channel
    Dec 21 and Dec 22 when the credits ran out; a warning a few days ahead
    lets the owner top up before the free voice has to take over.
  * Dead air: a channel with no successful Short yesterday and none today
    after every attempt has failed (rule 3: "if the daily run fails 2 days
    in a row on a channel, Discord gets an alert").

OpenAI has no balance endpoint for API keys, so its credits can't be read
without spending; an OpenAI outage still shows up through the dead-air check.

Stdlib only, like daily_guard.py.

Usage (end of the Daily Upload workflow):
    python3 youtube/credits_check.py --log pipeline_log.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from daily_guard import CHANNELS, MAX_ATTEMPTS, central, parse_ts  # noqa: E402

# About 3 days of Shorts on 3 channels plus one long-form (~700 characters a
# Short, ~9,000 a long-form). Override with ELEVENLABS_WARN_CHARS.
DEFAULT_WARN_CHARS = 15000


def _rows(log_lines: Iterable[str]) -> list[dict]:
    out = []
    for line in log_lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("kind") == "longform_teaser":
            continue
        out.append(row)
    return out


def dead_air(log_lines: Iterable[str], today: date) -> list[str]:
    """Channels with no successful Short yesterday, and none today after
    MAX_ATTEMPTS failed attempts (so later slots have nothing left to try)."""
    yesterday = today - timedelta(days=1)
    ok: dict[date, set[str]] = {today: set(), yesterday: set()}
    failed_today: dict[str, int] = {c: 0 for c in CHANNELS}
    for row in _rows(log_lines):
        ts = parse_ts(str(row.get("timestamp", "")))
        ch = row.get("channel")
        if not ts or ch not in CHANNELS:
            continue
        day = central(ts).date()
        if day not in ok:
            continue
        if row.get("status") in ("success", "held_for_review"):
            ok[day].add(ch)
        elif row.get("status") == "failed" and day == today:
            failed_today[ch] += 1
    return [
        c for c in CHANNELS
        if c not in ok[yesterday] and c not in ok[today] and failed_today[c] >= MAX_ATTEMPTS
    ]


def elevenlabs_remaining(api_key: str, timeout: float = 15) -> int | None:
    """Characters left this billing period, or None if it can't be read."""
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/user/subscription",
        headers={"xi-api-key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https URL)
            data = json.loads(resp.read().decode("utf-8"))
        return int(data["character_limit"]) - int(data["character_count"])
    except Exception as exc:  # noqa: BLE001
        print(f"[credits] Could not read ElevenLabs balance: {exc}")
        return None


def messages(remaining: int | None, warn_at: int, dark: list[str]) -> list[str]:
    out = []
    if remaining is not None and remaining < warn_at:
        out.append(
            f"**ElevenLabs credits low:** {max(remaining, 0):,} characters left "
            f"(warning below {warn_at:,}). Shorts fall back to the free voice when it runs out."
        )
    if dark:
        names = ", ".join(c.title() for c in dark)
        out.append(
            f"**No Short for 2 days on {names}** (cadence rule 3). Every attempt today failed; "
            "check the Daily Upload run log."
        )
    return out


def notify(text: str) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        print("[credits] DISCORD_WEBHOOK_URL not set; not sent")
        return
    body = json.dumps({"content": text}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=15)  # noqa: S310
    except Exception as exc:  # noqa: BLE001
        print(f"[credits] Discord send failed: {exc}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--log", default="pipeline_log.jsonl")
    args = ap.parse_args(argv)

    lines = Path(args.log).read_text(encoding="utf-8").splitlines() if Path(args.log).exists() else []
    today = central(datetime.now(timezone.utc)).date()
    dark = dead_air(lines, today)

    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    remaining = elevenlabs_remaining(key) if key else None
    try:
        warn_at = int(os.environ.get("ELEVENLABS_WARN_CHARS", DEFAULT_WARN_CHARS))
    except ValueError:
        warn_at = DEFAULT_WARN_CHARS

    print(f"[credits] ElevenLabs characters left: {remaining if remaining is not None else 'unknown'}; "
          f"dead air: {', '.join(dark) or 'none'}")
    for msg in messages(remaining, warn_at, dark):
        print(msg)
        notify(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
