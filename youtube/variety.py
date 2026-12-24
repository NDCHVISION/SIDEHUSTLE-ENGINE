"""
youtube/variety.py
Anti-repetition layer for the legacy (freestyle) generator.

The legacy pipeline used to pick from ~10 seed topics and 50 canned hooks
at random, with no memory of what it had already published. Over ~470
uploads that produced the same handful of videos over and over (e.g.
"how billionaires spend their weekends" x29).

This module adds:
  * a larger, specific topic library per channel (youtube/topics/<channel>_topics.txt,
    plus the v2 Finance topic universe titles for Finance),
  * a no-repeat rule driven by pipeline_log.jsonl (what actually shipped),
  * rotating video formats so every Short doesn't have the same shape,
  * style guidance that shows the script writer recent titles to avoid.

Everything here is pure / file-reading only and safe to call from the
pipeline; any failure falls back to the old behaviour.
"""

from __future__ import annotations

import collections
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

ROOT = Path(__file__).parent.parent
PIPELINE_LOG = ROOT / "pipeline_log.jsonl"
TOPICS_DIR = Path(__file__).parent / "topics"
FINANCE_UNIVERSE = Path(__file__).parent / "v2" / "config" / "finance_topic_universe.json"

# How many of the channel's most recent uploads a topic / hook / format
# must be absent from before it can be used again.
TOPIC_COOLDOWN = 45
HOOK_COOLDOWN = 25
FORMAT_COOLDOWN = 2
RECENT_TITLES_IN_PROMPT = 30
# Title openings: look at this many recent titles; ban an opening once it
# repeats. Plus words that read as clickbait/template on every channel.
OPENER_WINDOW = 15
ALWAYS_BANNED_TITLE_WORDS = ("secret", "secrets", "shocking", "you won't believe", "nobody tells you")
# A channel can opt back into some of those words (title_words_allowed in its
# YAML), capped so they never become a template: an allowed word is usable only
# if none of the channel's last TITLE_WORD_CAP_WINDOW titles used one.
# Luxury opts back into "secret"/"secrets": its best Shorts before Oct 10 used
# them (see docs/channel_reviews/2026-12-06_trend_review.md).
TITLE_WORD_CAP_WINDOW = 4

# Rotating structures. Each one is a different ~30-second shape, so a
# viewer who watches three in a row sees three different kinds of video.
FORMATS: dict[str, str] = {
    "myth_vs_fact": (
        "FORMAT: Myth vs. fact. Open by stating a belief most viewers hold, then "
        "dismantle it with one clear piece of evidence or reasoning, then give the "
        "corrected rule they should use instead."
    ),
    "the_math": (
        "FORMAT: Do the math on screen. Walk through ONE concrete worked example with "
        "real numbers (clearly labelled as an example), step by step, so the viewer "
        "could redo it on a calculator. Say each number slowly."
    ),
    "a_vs_b": (
        "FORMAT: Head-to-head comparison. Pick two specific options, compare them on "
        "2-3 concrete criteria, and end with who each option is actually right for. "
        "No fence-sitting."
    ),
    "three_mistakes": (
        "FORMAT: Three mistakes. Name three specific, common mistakes related to the "
        "topic, each with a one-line fix. Number them out loud."
    ),
    "how_it_works": (
        "FORMAT: How it actually works. Explain the hidden mechanism behind the topic "
        "as a short chain of cause and effect (\"first X happens, which means Y...\"). "
        "The payoff is the viewer finally understanding something they use every day."
    ),
    "one_move": (
        "FORMAT: One move, done properly. Teach a single actionable step in enough "
        "detail that the viewer could do it today, including the exact place to "
        "click/ask/check and the one thing that trips people up."
    ),
    "case_example": (
        "FORMAT: A short illustrative case. Follow one hypothetical person (say it is "
        "hypothetical) through a specific situation and what changes when they apply "
        "the idea. Concrete numbers, a clear before and after."
    ),
}

INTEGRITY_RULES = (
    "INTEGRITY RULES:\n"
    "- No first-person income or results claims (no \"I made $500 in a day\").\n"
    "- Do not invent statistics. Use figures from the research brief if provided; "
    "otherwise use widely known, verifiable facts or say the number is an example.\n"
    "- It is currently {year}. Never present an earlier year as the current one, and "
    "avoid putting a year in the title unless the topic genuinely depends on it."
)


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

def load_history(channel: str, path: Path = PIPELINE_LOG, limit: int = 2000) -> list[dict[str, Any]]:
    """Most recent successful uploads for `channel`, newest first."""
    rows: list[dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("channel") == channel and row.get("status") == "success":
                    rows.append(row)
    except OSError:
        return []
    rows.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    return rows[:limit]


def _norm(text: Optional[str]) -> str:
    return " ".join(str(text or "").lower().split())


# ---------------------------------------------------------------------------
# Topic library
# ---------------------------------------------------------------------------

def _read_lines(path: Path) -> list[str]:
    try:
        return [
            ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")
        ]
    except OSError:
        return []


def load_topic_library(channel: str, seed_topics: Iterable[str] = ()) -> list[str]:
    """
    Specific topics for this channel, deduplicated, order preserved.
    Falls back to the channel YAML's seed topics only if no library exists.
    """
    topics = _read_lines(TOPICS_DIR / f"{channel}_topics.txt")
    if channel == "finance":
        try:
            universe = json.loads(FINANCE_UNIVERSE.read_text(encoding="utf-8"))
            topics += [t["title"] for t in universe.get("topics", []) if t.get("title")]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    if not topics:
        topics = list(seed_topics)
    seen: set[str] = set()
    out: list[str] = []
    for t in topics:
        key = _norm(t)
        if key and key not in seen:
            seen.add(key)
            out.append(t)
    return out


def pick_fresh(
    candidates: list[str],
    recent: list[str],
    cooldown: int,
    rng: random.Random | None = None,
) -> Optional[str]:
    """
    Random candidate not among the `cooldown` most recent values. If every
    candidate is on cooldown, returns the one used longest ago (or never).
    `recent` is newest first.
    """
    if not candidates:
        return None
    rng = rng or random
    blocked = {_norm(v) for v in recent[:cooldown]}
    fresh = [c for c in candidates if _norm(c) not in blocked]
    if fresh:
        return rng.choice(fresh)
    # Everything is on cooldown: least recently used wins.
    last_seen = {}
    for i, v in enumerate(recent):
        last_seen.setdefault(_norm(v), i)
    return max(candidates, key=lambda c: last_seen.get(_norm(c), len(recent) + 1))


def select_topic(
    channel: str,
    seed_topics: Iterable[str],
    history: list[dict[str, Any]],
    preferred: Iterable[str] = (),
    rng: random.Random | None = None,
) -> str:
    """
    Pick a topic that hasn't shipped recently. `preferred` (analytics winners
    or trending topics) are tried first, but are subject to the same cooldown.
    """
    recent = [h.get("topic", "") for h in history]
    blocked = {_norm(r) for r in recent[:TOPIC_COOLDOWN]}
    ever = {_norm(r) for r in recent}
    pick = (rng or random).choice
    # Never-published topics first (owner's rule: don't repeat), then the cooldown fallback.
    never_preferred = [p for p in preferred if p and _norm(p) not in ever]
    if never_preferred:
        return pick(never_preferred)
    library = load_topic_library(channel, seed_topics)
    never = [t for t in library if _norm(t) not in ever]
    if never:
        # The hand-written lane file goes before the older system topics (Finance has both).
        lane = {_norm(t) for t in _read_lines(TOPICS_DIR / f"{channel}_topics.txt")}
        return pick([t for t in never if _norm(t) in lane] or never)
    fresh_preferred = [p for p in preferred if p and _norm(p) not in blocked]
    if fresh_preferred:
        return pick(fresh_preferred)
    return pick_fresh(library, recent, TOPIC_COOLDOWN, rng) or random.choice(list(seed_topics) or ["general tips"])


_HOOK_STOP = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "is", "are",
    "it", "its", "you", "your", "how", "why", "what", "when", "that", "this", "they",
    "their", "do", "does", "can", "be", "from", "by", "at", "as", "not", "more", "most",
    "than", "into", "over", "one", "actually", "really", "people", "here", "s", "t",
    "before", "after", "about", "just", "only", "every", "some", "will", "would", "could",
    "so", "if", "up", "no", "my", "me", "we", "us", "all", "get", "use", "work", "works",
    "make", "makes", "know", "need", "want", "right", "now", "today", "real", "explained",
    # Filler that matched unrelated hooks (e.g. "same-day" ACH topic -> "same salary"
    # retirement hook) and words every video in a niche shares.
    "same", "two", "three", "day", "days", "year", "years", "new", "way", "ways", "thing",
    "things", "time", "much", "many", "other", "still", "even", "never", "first", "last",
    "money", "tech",
}


def _hook_words(text: str) -> set[str]:
    words = set()
    for w in re.findall(r"[a-z0-9$]+", (text or "").lower()):
        if w in _HOOK_STOP or len(w) < 2:
            continue
        # crude stem so "taxes"/"tax", "homes"/"home", "passwords"/"password" match
        for suffix in ("ies", "es", "s"):
            if w.endswith(suffix) and len(w) - len(suffix) >= 3:
                w = w[: -len(suffix)] + ("y" if suffix == "ies" else "")
                break
        words.add(w)
    return words


def select_hook(
    hooks: list[str],
    history: list[dict[str, Any]],
    rng: random.Random | None = None,
    topic: str = "",
    fallback: bool = True,
) -> str:
    """
    Pick an example opener that is off cooldown. When a topic is given, prefer
    the hooks that share the most words with it, so the example points the
    script toward this topic instead of an unrelated one; ties are random.

    With fallback=False, a topic that shares no words with any hook gets ""
    (no example) instead of a random unrelated one, so an off-topic example
    can't pull the opening line away from the topic.
    """
    recent = [h.get("hook", "") or "" for h in history]
    rng = rng or random
    if topic:
        blocked = {_norm(v) for v in recent[:HOOK_COOLDOWN]}
        fresh = [h for h in hooks if _norm(h) not in blocked] or list(hooks)
        topic_words = _hook_words(topic)
        scored = [(len(topic_words & _hook_words(h)), h) for h in fresh]
        best = max((s for s, _ in scored), default=0)
        if best > 0:
            return rng.choice([h for s, h in scored if s == best])
        if not fallback:
            return ""
    return pick_fresh(hooks, recent, HOOK_COOLDOWN, rng) or rng.choice(hooks)


def select_format(history: list[dict[str, Any]], rng: random.Random | None = None) -> str:
    recent = [h.get("video_format_style", "") or "" for h in history]
    return pick_fresh(list(FORMATS), recent, FORMAT_COOLDOWN, rng) or "how_it_works"


# ---------------------------------------------------------------------------
# Prompt guidance
# ---------------------------------------------------------------------------

def overused_openers(history: list[dict[str, Any]], window: int = OPENER_WINDOW) -> list[str]:
    """Two-word title openings used 2+ times, or first words used 4+ times, in recent titles."""
    titles = [h.get("title_a") or "" for h in history][:window]
    words = [re.findall(r"[a-z0-9$']+", t.lower()) for t in titles]
    words = [w for w in words if len(w) >= 2]
    two = collections.Counter(" ".join(w[:2]) for w in words)
    one = collections.Counter(w[0] for w in words)
    banned = [k for k, n in two.items() if n >= 2] + [k for k, n in one.items() if n >= 4]
    return sorted(set(banned))


def title_words_allowed_now(allowed: Iterable[str], history: list[dict[str, Any]],
                            window: int = TITLE_WORD_CAP_WINDOW) -> list[str]:
    """The channel's opted-in banned words that are usable for this video.

    Empty if any of the last ``window`` titles already used one of them, so at
    most 1 title in every ``window + 1`` carries such a word.
    """
    words = [w.strip().lower() for w in allowed or () if str(w).strip()]
    words = [w for w in words if w in ALWAYS_BANNED_TITLE_WORDS]
    if not words:
        return []
    recent = [(h.get("title_used") == "b" and h.get("title_b")) or h.get("title_a") or ""
              for h in history][:window]
    for t in recent:
        tl = t.lower()
        if any(re.search(rf"\b{re.escape(w)}\b", tl) for w in words):
            return []
    return words


def build_style_guidance(
    format_key: str,
    history: list[dict[str, Any]],
    now: datetime | None = None,
    point_of_view: str = "",
    allowed_title_words: Iterable[str] = (),
) -> str:
    """Format instructions + recent titles to avoid + integrity rules."""
    now = now or datetime.now(timezone.utc)
    parts = [
        FORMATS.get(format_key, FORMATS["how_it_works"])
        + " If this format genuinely cannot fit the topic, use whichever of these fits best "
        "instead: myth vs. fact, a worked example with numbers, a head-to-head comparison, "
        "three mistakes, how it works, or one actionable move."
    ]

    if point_of_view:
        parts.append("CHANNEL POINT OF VIEW (every video should feel like it comes from this "
                     "specific channel, not a generic template):\n" + point_of_view)

    openers = overused_openers(history)
    allowed = set(allowed_title_words or ())
    banned = ", ".join(f'"{o}"' for o in openers + [w for w in ALWAYS_BANNED_TITLE_WORDS if w not in allowed])
    parts.append(f"TITLES: do not start a title with, or use, any of: {banned}. "
                 "Vary title structure from the recent titles below.")
    if allowed:
        parts.append("TITLES MAY USE: " + ", ".join(f'"{w}"' for w in sorted(allowed))
                     + " in this video's title if it fits the topic honestly (the script must "
                     "actually reveal the rule or fact the word promises).")

    titles: list[str] = []
    for h in history:
        for key in ("title_a", "title_b"):
            t = h.get(key)
            if t and t not in titles:
                titles.append(t)
        if len(titles) >= RECENT_TITLES_IN_PROMPT:
            break
    if titles:
        listed = "\n".join(f"- {t}" for t in titles[:RECENT_TITLES_IN_PROMPT])
        parts.append(
            "RECENTLY PUBLISHED ON THIS CHANNEL (do NOT repeat these angles, claims, "
            "title patterns or opening lines; find a genuinely different take):\n" + listed
        )

    parts.append(INTEGRITY_RULES.format(year=now.year))
    return "\n\n".join(parts)
