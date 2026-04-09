"""
youtube/trending_topics.py
Fetches live trending search topics for a niche using Google Trends (pytrends).

Used by pipeline.py to supplement static seed topics with real-time trending data.
Results are cached per-run to avoid redundant API calls across channels.
"""

import random
import time
from typing import Any

# Maps channel niche names to seed keywords for Trends queries
NICHE_SEED_KEYWORDS: dict[str, list[str]] = {
    "finance": [
        "passive income", "investing", "money habits",
        "wealth building", "financial freedom",
    ],
    "tech": [
        "artificial intelligence", "technology news",
        "software tools", "startup", "gadgets",
    ],
    "luxury": [
        "luxury lifestyle", "millionaire habits",
        "expensive cars", "wealth mindset", "premium brands",
    ],
}

# Target geographies (rotated randomly for variety)
GEO_TARGETS = ["US", "GB", "AU", "CA"]

# Simple in-process cache: {niche: [topics]}
_cache: dict[str, list[str]] = {}


def get_trending_topics(niche: str, count: int = 5) -> list[str]:
    """
    Return trending search queries related to the given niche.

    Pulls from Google Trends "related queries" for a randomly-chosen seed
    keyword in the niche, using a random target geo from the four main
    English-speaking markets. Results are cached in-process to avoid
    hammering the Trends API when multiple channels run back-to-back.

    Args:
        niche:  Channel niche identifier ("finance", "tech", "luxury").
        count:  Maximum number of topics to return.

    Returns:
        List of trending topic strings. Returns empty list on any failure
        so callers can fall back to seed topics without crashing.
    """
    if niche in _cache and _cache[niche]:
        cached = _cache[niche]
        random.shuffle(cached)
        return cached[:count]

    try:
        from pytrends.request import TrendReq  # type: ignore[import]
    except ImportError:
        print("[trending_topics] pytrends not installed — skipping trending lookup.")
        return []

    seed_keywords = NICHE_SEED_KEYWORDS.get(niche, [niche])
    seed = random.choice(seed_keywords)
    geo = random.choice(GEO_TARGETS)

    try:
        pt = TrendReq(hl="en-US", tz=0, timeout=(10, 30), retries=2, backoff_factor=0.5)
        pt.build_payload([seed], cat=0, timeframe="now 7-d", geo=geo)

        # Brief pause to avoid rate limiting if multiple niches run close together
        time.sleep(1)

        related: dict[str, Any] = pt.related_queries()
        topics: list[str] = []

        data = related.get(seed, {})

        top_df = data.get("top")
        if top_df is not None and not top_df.empty:
            topics.extend(top_df["query"].head(count).tolist())

        # Fill remainder from rising queries if needed
        if len(topics) < count:
            rising_df = data.get("rising")
            if rising_df is not None and not rising_df.empty:
                topics.extend(rising_df["query"].head(count - len(topics)).tolist())

        if topics:
            _cache[niche] = topics
            print(
                f"[trending_topics] {len(topics)} topics for niche={niche!r}, "
                f"seed={seed!r}, geo={geo}"
            )
        else:
            print(f"[trending_topics] No trending data returned for seed={seed!r}.")

        return topics[:count]

    except Exception as exc:  # noqa: BLE001
        print(f"[trending_topics] pytrends request failed ({type(exc).__name__}): {exc}")
        return []
