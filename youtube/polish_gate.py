"""
youtube/polish_gate.py

The polish gate: nothing goes public unless it is on point.

final_qa.py already stops a *broken* file (no audio, wrong shape, too long).
This gate runs right after it and decides whether a working video is
*polished enough to publish*. A video that misses any check is still
uploaded, but as private with no publish time: it is held for review, the
reasons go to Discord and the pipeline log, and the owner makes it public in
YouTube Studio once it is fixed or approved. A held video is not cross-posted
to TikTok/Instagram and gets no title A/B test.

Holds (each one keeps the video private):
  * any final_qa warning: black first frame, an opening second that barely
    moves, loudness off -14 LUFS, true peak over -1 dBTP
  * a Short below 1080 px on its short side
  * a Short shorter than MIN_SECONDS or longer than MAX_SECONDS
  * a black stretch of BLACK_MIN_SECONDS or more after the opening
  * a frozen picture of FREEZE_MIN_SECONDS or more
  * a script outside MIN_WORDS..MAX_WORDS words
  * fewer than MIN_CLIPS distinct footage clips
  * the same topic or title already went out on this YouTube channel
    (youtube/channel_catalog.py, listed in docs/YOUTUBE_SCHEDULE.md)
  * the script (or, for older logs, the opening line) is too close to a
    Short from the last 30 days on any channel (youtube/cross_channel.py)
Notes (reported, do not hold):
  * stock footage only (AI footage not generated)
  * the topic came from the fallback generator because the v2 queue was empty

POLISH_GATE=warn turns every hold into a note (publishes as before).
Any other value, or unset, enforces the gate.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from typing import Any

MIN_SHORT_SIDE = 1080
MIN_SECONDS = 15.0
MAX_SECONDS = 60.0
BLACK_MIN_SECONDS = 0.5
FREEZE_MIN_SECONDS = 2.0
MIN_WORDS = 60
MAX_WORDS = 120
MIN_CLIPS = 4


def enforced() -> bool:
    return os.environ.get("POLISH_GATE", "enforce").strip().lower() != "warn"


# ---------------------------------------------------------------------------
# Parsing (pure, unit-tested)
# ---------------------------------------------------------------------------

def parse_blackdetect(stderr: str) -> list[tuple[float, float]]:
    """(start, duration) of each black stretch ffmpeg's blackdetect reports."""
    out = []
    for m in re.finditer(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)\s+black_duration:\s*([\d.]+)", stderr):
        out.append((float(m.group(1)), float(m.group(3))))
    return out


def parse_freezedetect(stderr: str) -> list[tuple[float, float]]:
    """(start, duration) of each frozen stretch ffmpeg's freezedetect reports."""
    starts = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", stderr)]
    durs = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", stderr)]
    return list(zip(starts, durs))


def assess(qa: dict[str, Any], qa_warnings: list[str], ctx: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(holds, notes) for a finished Short.

    qa: final_qa measurements plus optional 'black' / 'freeze' lists of (start, duration).
    ctx: word_count, clip_count, footage_source ('ai'|'stock'), topic_fallback (bool),
    repeat_of (earlier uploads of this topic/title on the same YouTube channel),
    near_duplicates (cross_channel.check matches on any channel).
    """
    holds: list[str] = [f"final check: {w}" for w in qa_warnings]
    notes: list[str] = []

    w, h = int(qa.get("width") or 0), int(qa.get("height") or 0)
    if w and h and min(w, h) < MIN_SHORT_SIDE:
        holds.append(f"resolution {w}x{h}, needs {MIN_SHORT_SIDE} px on the short side")
    dur = float(qa.get("duration") or 0.0)
    if dur and not (MIN_SECONDS <= dur <= MAX_SECONDS):
        holds.append(f"runs {dur:.1f} s, outside {MIN_SECONDS:.0f}-{MAX_SECONDS:.0f} s")
    for start, length in qa.get("black") or []:
        if length >= BLACK_MIN_SECONDS and start >= 0.2:  # the opening frame is final_qa's check
            holds.append(f"black for {length:.1f} s at {start:.1f} s")
            break
    for start, length in qa.get("freeze") or []:
        if length >= FREEZE_MIN_SECONDS:
            holds.append(f"picture frozen for {length:.1f} s at {start:.1f} s")
            break

    words = ctx.get("word_count")
    if isinstance(words, int) and words and not (MIN_WORDS <= words <= MAX_WORDS):
        holds.append(f"script is {words} words, outside {MIN_WORDS}-{MAX_WORDS}")
    clips = ctx.get("clip_count")
    if isinstance(clips, int) and clips < MIN_CLIPS:
        holds.append(f"only {clips} footage clip(s), needs at least {MIN_CLIPS}")

    repeat = ctx.get("repeat_of") or []
    if repeat:
        holds.append(f"already published on this channel: {', '.join(repeat[:3])}")

    dupes = ctx.get("near_duplicates") or []
    if dupes:
        holds.append("too close to an earlier Short (rewrite the angle): " + "; ".join(dupes[:2]))

    if ctx.get("footage_source") == "stock":
        notes.append("stock footage only (AI footage not generated)")
    if ctx.get("topic_fallback"):
        notes.append("topic from the fallback generator (v2 queue was empty)")
    return holds, notes


# ---------------------------------------------------------------------------
# ffmpeg measurement
# ---------------------------------------------------------------------------

def measure_defects(path: str) -> dict[str, list[tuple[float, float]]]:
    """Black and frozen stretches across the whole video (empty if ffmpeg is missing)."""
    if not shutil.which("ffmpeg"):
        return {"black": [], "freeze": []}
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-an",
         "-vf", f"scale=270:-2,blackdetect=d={BLACK_MIN_SECONDS}:pix_th=0.08,"
                f"freezedetect=n=0.002:d={FREEZE_MIN_SECONDS}",
         "-f", "null", "-"],
        capture_output=True, text=True, timeout=900,
    )
    return {"black": parse_blackdetect(r.stderr), "freeze": parse_freezedetect(r.stderr)}
