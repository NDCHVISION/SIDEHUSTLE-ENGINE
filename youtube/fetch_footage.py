"""
youtube/fetch_footage.py
Downloads royalty-free stock footage from Pexels and Pixabay.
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
}


def extract_keywords(text: str, top_n: int = 3) -> list[str]:
    """Extract the top N meaningful keywords from a text block."""
    words = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())
    filtered = [w for w in words if w not in STOP_WORDS]
    most_common = Counter(filtered).most_common(top_n)
    return [word for word, _ in most_common]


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
        print(f"[fetch_footage] Downloaded → {dest}")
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
) -> list[str]:
    """
    Fetch royalty-free stock video clips matching the given keywords.

    Tries Pexels first, falls back to Pixabay. Downloads clips to temp/footage/.

    Args:
        keywords:    Search terms (e.g. extracted from script).
        count:       Total number of clips to return.
        orientation: "portrait" or "landscape".

    Returns:
        List of local file paths to downloaded clips.
    """
    FOOTAGE_DIR.mkdir(parents=True, exist_ok=True)
    candidates: list[dict[str, Any]] = []
    per_keyword = max(1, (count + len(keywords) - 1) // len(keywords)) if keywords else count

    for kw in keywords:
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
    kws = extract_keywords(test_script)
    print(f"Keywords: {kws}")
    clips = fetch_footage(kws, count=4)
    print(f"Clips: {clips}")
