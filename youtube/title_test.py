"""
youtube/title_test.py

Our own title test for Shorts. YouTube's built-in A/B test (Studio, "Test &
compare") covers long-form titles and thumbnails only, so Shorts need this.

Each Short is uploaded with one of two titles the script wrote:
  a: keyword-first SEO title     b: curiosity-angle title
ab_test.py records the Short's views about 24 h after it goes public. Here
those results decide how often each style is used next, by Thompson
sampling on "reached REACH_VIEWS views": the style that reaches viewers more
often is picked more often, but each style keeps at least MIN_SHARE of
uploads so the test never stops learning. Titles are never changed after
upload (changing a live Short's title throws away the test and can drop
#Shorts).

Stdlib only.
"""
from __future__ import annotations

import random
from typing import Any, Iterable

ARMS = ("a", "b")
REACH_VIEWS = 20      # a Short "reached" people if it had this many views at ~24 h
MIN_SHARE = 0.2       # each style keeps at least this share of uploads
MIN_RESULTS = 20      # below this many results per style, pick 50/50


def arm_stats(entries: Iterable[dict[str, Any]], channel: str | None = None) -> dict[str, dict[str, float]]:
    """Per style: results (n), reached count and mean views, from evaluated tests with real views.

    `channel` filters on the channel the Short was posted to (upload_channel,
    falling back to channel), since audiences differ by channel.
    """
    out = {arm: {"n": 0, "reached": 0, "views": 0} for arm in ARMS}
    for e in entries:
        if not e.get("evaluated") or e.get("title_used") not in ARMS:
            continue
        views = e.get("views")
        if not isinstance(views, int) or isinstance(views, bool) or views < 0:
            continue
        if channel and (e.get("upload_channel") or e.get("channel")) != channel:
            continue
        s = out[e["title_used"]]
        s["n"] += 1
        s["views"] += views
        s["reached"] += views >= REACH_VIEWS
    for s in out.values():
        s["mean_views"] = round(s["views"] / s["n"], 2) if s["n"] else 0.0
        s["reach_rate"] = round(s["reached"] / s["n"], 4) if s["n"] else 0.0
    return out


def b_share(stats: dict[str, dict[str, float]], rng: random.Random | None = None, draws: int = 2000) -> float:
    """Share of uploads that should use title b: P(b reaches more often), clamped to [MIN_SHARE, 1-MIN_SHARE]."""
    a, b = stats["a"], stats["b"]
    if min(a["n"], b["n"]) < MIN_RESULTS:
        return 0.5
    rng = rng or random.Random(0)
    wins = 0
    for _ in range(draws):
        pa = rng.betavariate(1 + a["reached"], 1 + a["n"] - a["reached"])
        pb = rng.betavariate(1 + b["reached"], 1 + b["n"] - b["reached"])
        wins += pb > pa
    p = wins / draws
    return min(max(p, MIN_SHARE), 1 - MIN_SHARE)


def choose_arm(entries: Iterable[dict[str, Any]], channel: str | None = None,
               rng: random.Random | None = None) -> tuple[str, float]:
    """Pick 'a' or 'b' for the next upload. Returns (arm, b_share used)."""
    share = b_share(arm_stats(list(entries), channel))
    roll = (rng or random).random()
    return ("b" if roll < share else "a"), share
