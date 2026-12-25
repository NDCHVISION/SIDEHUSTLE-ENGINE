"""
youtube/voice_report.py
Does the free voice (Kokoro) cost views against ElevenLabs?

Joins pipeline_log.jsonl (which voice, which script structure) with
pending_ab_tests.json (7-day views and percent watched) and writes
docs/VOICE_REPORT.md. The A/B workflow rebuilds it every 6 hours; it only
reports, it never changes a voice or a video.

    python youtube/voice_report.py            # print it
    python youtube/voice_report.py --write    # save docs/VOICE_REPORT.md
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
LOG = ROOT / "pipeline_log.jsonl"
PENDING = ROOT / "pending_ab_tests.json"
OUT = ROOT / "docs" / "VOICE_REPORT.md"

START = "2026-12-08"            # first day after the topic rotation: every Short on its own channel
VOICE_LOGGED_FROM = "2026-12-23"  # voice_provider is logged from here; earlier Shorts were ElevenLabs
CHANNELS = ("finance", "tech", "luxury")
# The new look shipped the night of Dec 23, so ElevenLabs Shorts before it and free-voice
# Shorts after it can't be compared. Only Tech's alternating test decides.
NEW_LOOK_FROM = "2026-12-24"
TEST_CHANNEL = "tech"
MIN_PER_VOICE = 10              # cadence rule 4: no decision on fewer than 10 Shorts
MIN_VIEWS_FOR_WATCHED = 20      # under this, one viewer swings it: first readings ran 0% to 228%
CLEAR_GAP = 0.5                 # median down 50%+, the same bar as the weekly trend check
LABEL = {"elevenlabs": "ElevenLabs", "kokoro": "Free voice"}


def load_rows(log_text: str, pending: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per published Short since START that has a known voice."""
    results = {e.get("video_id"): e for e in pending}
    rows = []
    for line in log_text.splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        day, vid = str(r.get("timestamp", ""))[:10], r.get("youtube_video_id")
        channel = r.get("channel")
        if r.get("status") != "success" or not vid or day < START:
            continue
        if (r.get("upload_channel") or channel) != channel:
            continue
        voice = r.get("voice_provider") or ("elevenlabs" if day < VOICE_LOGGED_FROM else "")
        if voice not in LABEL:
            continue
        e = results.get(vid, {})
        watched = e.get("viewed_pct_7d")
        if not watched or (e.get("views_7d") or 0) < MIN_VIEWS_FOR_WATCHED:  # YouTube also reports 0 for "no data"
            watched = None
        rows.append({
            "day": day, "channel": channel, "voice": voice, "id": vid,
            "title": str(r.get("title_b" if r.get("title_used") == "b" else "title_a") or vid).replace("|", "/"),
            "structure": r.get("script_structure") or "classic",
            "plan": r.get("voice_plan"),
            "views": e.get("views_7d"), "watched": watched,
        })
    return rows


def _median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None


def _cells(rows: list[dict[str, Any]]) -> str:
    views = [r["views"] for r in rows if r["views"] is not None]
    watched = [r["watched"] for r in rows if r["watched"] is not None]
    med, pct = _median(views), _median(watched)
    return (f"{len(rows)} | {len(views)} | {'–' if med is None else f'{med:g}'} | "
            f"{sum(v >= 100 for v in views) if views else '–'} | "
            f"{'–' if pct is None else f'{pct:.0f}% (n={len(watched)})'}")


def voice_test_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tech Shorts in the alternating test that used the voice planned for their day.

    Starts at the first ElevenLabs Short: until credits renew every day is a free-voice day.
    """
    planned = [r for r in rows if r["channel"] == TEST_CHANNEL and r["day"] >= NEW_LOOK_FROM and r.get("plan")]
    first = min((r["day"] for r in planned if r["voice"] == "elevenlabs"), default=None)
    return [r for r in planned if first and r["day"] >= first and r["voice"] == r["plan"]]


def verdict(rows: list[dict[str, Any]]) -> str:
    tested = voice_test_rows(rows)
    if not tested:
        return "**Not started.** The Tech voice test counts from its first ElevenLabs Short (credits due Dec 28)."
    views = {v: [r["views"] for r in tested if r["voice"] == v and r["views"] is not None] for v in LABEL}
    free, paid = views["kokoro"], views["elevenlabs"]
    if min(len(free), len(paid)) < MIN_PER_VOICE:
        return (f"**Too early to call.** The Tech test has {len(free)} free-voice and {len(paid)} "
                f"ElevenLabs Shorts with 7-day views; each voice needs {MIN_PER_VOICE}.")
    f, p = statistics.median(free), statistics.median(paid)
    if f <= p * CLEAR_GAP:
        call = "**The free voice is getting clearly lower views.**"
    elif p <= f * CLEAR_GAP:
        call = "**The free voice is getting clearly higher views.**"
    else:
        call = "**No clear difference.**"
    return (f"{call} Tech test median: {f:g} views with the free voice ({len(free)} Shorts), "
            f"{p:g} with ElevenLabs ({len(paid)} Shorts).")


def build_report(rows: list[dict[str, Any]]) -> str:
    tested = voice_test_rows(rows)
    head = "Shorts | With 7-day views | Median views | At 100+ | Median % watched"
    out = [
        "# Voice report: free voice vs ElevenLabs", "",
        "Generated by `python youtube/voice_report.py --write`. **Don't edit by hand**; the A/B workflow rebuilds it.",
        "", verdict(rows), "",
        "## Tech voice test (every other day)", "",
        "| Voice | " + head + " |", "|---|---|---|---|---|---|",
        *(f"| {label} | " + _cells([r for r in tested if r["voice"] == v]) + " |" for v, label in LABEL.items()),
        "", "## All channels, for context only", "",
        f"Shorts posted since {START}, on their own channel. Views are taken at 7+ days; percent watched covers "
        f"the first 8 days, only for Shorts with {MIN_VIEWS_FOR_WATCHED}+ views.", "",
        "| Channel | Voice | " + head + " |", "|---|---|---|---|---|---|---|",
    ]
    for ch in CHANNELS:
        for v, label in LABEL.items():
            out.append(f"| {ch.title()} | {label} | "
                       + _cells([r for r in rows if r["channel"] == ch and r["voice"] == v]) + " |")
    loops = [r for r in rows if r["channel"] == "finance" and r["day"] >= VOICE_LOGGED_FROM]
    if any(r["structure"] == "open_loop" for r in loops):
        out += ["", "## Finance: open-loop test, split by voice", "",
                "| Script | Voice | " + head + " |", "|---|---|---|---|---|---|---|"]
        for s, name in (("open_loop", "Open loop"), ("classic", "Usual")):
            for v, label in LABEL.items():
                out.append(f"| {name} | {label} | "
                           + _cells([r for r in loops if r["structure"] == s and r["voice"] == v]) + " |")
    out += ["", "## Read it with care", "",
            "- The all-channels table can't settle it: the new look, scripts and topics shipped Dec 23, the same "
            "day as the free voice, so its two voices also differ in almost everything else.",
            "- Topic moves views more than anything else here. Percent watched is the better sign of whether the "
            "voice itself loses people.",
            "- Before Dec 23 the log has no voice field; those Shorts used ElevenLabs.",
            "", "## Every free-voice Short", "",
            "| Posted | Channel | Title | 7-day views | % watched |", "|---|---|---|---|---|"]
    for r in (r for r in rows if r["voice"] == "kokoro"):
        views = "waiting" if r["views"] is None else r["views"]
        pct = ("waiting" if r["views"] is None else "–") if r["watched"] is None else f"{r['watched']:.0f}%"
        out.append(f"| {r['day']} | {r['channel'].title()} | [{r['title']}](https://youtube.com/shorts/{r['id']}) "
                   f"| {views} | {pct} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    text = build_report(load_rows(LOG.read_text(encoding="utf-8"), json.loads(PENDING.read_text(encoding="utf-8"))))
    print(text)
    if args.write:
        OUT.write_text(text, encoding="utf-8")
