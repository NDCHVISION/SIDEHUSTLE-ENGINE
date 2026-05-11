"""
youtube/fetch_footage.py
Downloads royalty-free stock footage from Pexels and Pixabay.
Improved keyword extraction for better footage relevance.
"""
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

import requests

PEXELS_SEARCH_URL = "https://api.pexels.com/videos/search"
PIXABAY_SEARCH_URL = "https://pixabay.com/api/videos/"
FOOTAGE_DIR = Path(__file__).parent.parent / "temp" / "footage"
REQUEST_TIMEOUT = 30
CHUNK_SIZE = 8192  # bytes


# ---------------------------------------------------------------------------
# Keyword extraction
# ---------------------------------------------------------------------------

STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "that", "this", "it", "its", "you", "your", "we", "our", "they", "their",
    "i", "my", "me", "he", "she", "his", "her", "not", "no", "do", "does",
    "did", "have", "has", "had", "will", "would", "could", "should", "can",
    "may", "might", "about", "up", "out", "so", "if", "then", "what", "how",
    "why", "when", "who", "which", "all", "every", "most", "more", "some",
    "just", "only", "also", "than", "as", "into", "here", "there", "very",
    "like", "even", "still", "now", "get", "got", "make", "made", "thing",
    "things", "really", "want", "need", "know", "think", "say", "said",
    "people", "way", "take", "come", "going", "good", "new", "first",
    "look", "looking", "looks", "use", "using", "used", "work", "working",
    "pay", "paying", "paid", "give", "start", "keep", "let", "put", "tell",
}

# Channel-specific keyword boosts to improve footage relevance
NICHE_KEYWORDS = {
    "tech": ["technology", "computer", "software", "coding", "digital", "robot", "AI artificial intelligence"],
    "finance": ["money", "investment", "stock market", "banking", "wealth", "trading"],
    "luxury": ["luxury lifestyle", "expensive", "mansion", "supercar", "designer", "wealthy"],
}


def extract_keywords(text: str, top_n: int = 5, topic: str = "", niche: str = "") -> list[str]:
    """Extract the top N meaningful keywords from a text block.

    Args:
        text: The script or text to extract keywords from.
        top_n: Number of keywords to return from the text.
        topic: The video topic string (used as a direct search term).
        niche: The channel niche (e.g. 'tech', 'finance', 'luxury').

    Returns:
        List of search-ready keyword strings.
    """
    # Allow 2+ character words to capture terms like "AI"
    words = re.findall(r"\b[a-zA-Z]{2,}\b", text.lower())
    filtered = [w for w in words if w not in STOP_WORDS]
    most_common = Counter(filtered).most_common(top_n)
    keywords = [word for word, _ in most_common]

    # Extract meaningful words from topic (not the raw string)
    if topic:
        topic_words = re.findall(r"\b[a-zA-Z]{2,}\b", topic.lower())
        topic_filtered = [w for w in topic_words if w not in STOP_WORDS]
        # Prepend filtered topic words at the start
        for tw in reversed(topic_filtered):
            if tw not in [k.lower() for k in keywords]:
                keywords.insert(0, tw)

    # Append one niche-specific keyword to improve relevance
    niche_lower = niche.lower().strip()
    if niche_lower in NICHE_KEYWORDS:
        for nk in NICHE_KEYWORDS[niche_lower]:
            if nk not in keywords:
                keywords.append(nk)
                break

    # Deduplicate while preserving order
    seen = set()
    unique = []
    for kw in keywords:
        if kw.lower() not in seen:
            seen.add(kw.lower())
            unique.append(kw)
    print(f"[fetch_footage] Keywords for search: {unique}")
    return unique



# ---------------------------------------------------------------------------
# Pexels
# ---------------------------------------------------------------------------

def _search_pexels(keyword: str, count: int, orientation: str) -> list[dict[str, Any]]:
    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        resp = requests.get(
            PEXELS_SEARCH_URL,
            headers={"Authorization": api_key},
            params={"query": keyword, "orientation": orientation, "per_page": count},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        videos = resp.json().get("videos", [])
        results = []
        for v in videos:
            # Get the highest-res file that fits portrait
            files = sorted(
                v.get("video_files", []),
                key=lambda f: f.get("width", 0) * f.get("height", 0),
                reverse=True,
            )
            if files:
                results.append({"url": files[0]["link"], "source": "pexels"})
        return results
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Pexels error for '{keyword}': {exc}")
        return []


# ---------------------------------------------------------------------------
# Pixabay
# ---------------------------------------------------------------------------

def _search_pixabay(keyword: str, count: int) -> list[dict[str, Any]]:
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        resp = requests.get(
            PIXABAY_SEARCH_URL,
            params={
                "key": api_key,
                "q": keyword,
                "video_type": "film",
                "orientation": "vertical",
                "per_page": count,
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        results = []
        for h in hits:
            videos = h.get("videos", {})
            # Prefer medium quality for speed
            url = (
                videos.get("medium", {}).get("url")
                or videos.get("small", {}).get("url")
                or videos.get("large", {}).get("url")
            )
            if url:
                results.append({"url": url, "source": "pixabay"})
        return results
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Pixabay error for '{keyword}': {exc}")
        return []


# ---------------------------------------------------------------------------
# Downloader
# ---------------------------------------------------------------------------

def _download_clip(url: str, dest: Path) -> str | None:
    """Download a video clip to dest. Returns path on success, None on failure."""
    try:
        resp = requests.get(url, stream=True, timeout=60)
        resp.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                fh.write(chunk)
        print(f"[fetch_footage] Downloaded -> {dest}")
        return str(dest)
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Download failed for {url}: {exc}")
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_footage(
    keywords: list[str],
    count: int = 8,
    orientation: str = "portrait",
    topic: str = "",
) -> list[str]:
    """
    Fetch royalty-free stock video clips matching the given keywords.

    Tries Pexels first, falls back to Pixabay. Downloads clips to temp/footage/.

    Args:
        keywords: Search terms (e.g. extracted from script).
        count: Total number of clips to return.
        orientation: "portrait" or "landscape".

    Returns:
        List of local file paths to downloaded clips.
    """
    FOOTAGE_DIR.mkdir(parents=True, exist_ok=True)
    candidates: list[dict[str, Any]] = []
    # Topic phrase first - far better relevance than individual keywords
    search_terms: list[str] = []
    if topic:
        search_terms.append(topic)
    search_terms.extend([kw for kw in keywords if kw.lower() not in topic.lower()])
    per_keyword = max(1, (count + len(search_terms) - 1) // len(search_terms)) if search_terms else count

    for kw in search_terms:
        clips = _search_pexels(kw, per_keyword, orientation)
        if not clips:
            clips = _search_pixabay(kw, per_keyword)
        candidates.extend(clips)
        if len(candidates) >= count:
            break

    paths: list[str] = []
    for i, clip in enumerate(candidates[:count]):
        ext = ".mp4"
        dest = FOOTAGE_DIR / f"clip_{i:03d}_{clip['source']}{ext}"
        result = _download_clip(clip["url"], dest)
        if result:
            paths.append(result)

    print(f"[fetch_footage] Fetched {len(paths)}/{count} clips.")
    return paths


if __name__ == "__main__":
    test_script = (
        "Passive income streams assets investment compound interest wealth building "
        "money habits millionaires Warren Buffett"
    )
    kws = extract_keywords(test_script, topic="passive income strategies", niche="finance")
    print(f"Keywords: {kws}")
    clips = fetch_footage(kws, count=4)
    print(f"Clips: {clips}")
