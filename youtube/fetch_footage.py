"""
youtube/fetch_footage.py
Downloads royalty-free stock footage from Pexels and Pixabay.
Improved keyword extraction for better footage relevance.
"""
import os
import random
import re
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field as dataclass_field
from pathlib import Path
from typing import Any, Callable, Optional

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

_waited = 0.0


def _pexels_get(**kwargs: Any) -> requests.Response:
    """A Pexels search that waits out the hourly limit (429) instead of giving up.

    Dec 24, 2026: two long-forms in one hour used up the limit, and every later search fell
    through to loosely matched clips (a moose in a tipping video). PEXELS_WAIT_SECONDS caps
    the total wait per run; the workflows set it.
    """
    global _waited
    while True:
        resp = requests.get(PEXELS_SEARCH_URL, timeout=REQUEST_TIMEOUT, **kwargs)
        left = float(os.environ.get("PEXELS_WAIT_SECONDS") or 0) - _waited
        if resp.status_code != 429 or left <= 0:
            return resp
        nap = min(120.0, left)
        print(f"[fetch_footage] Pexels hourly limit reached; waiting {nap:.0f} s ({left:.0f} s left)")
        time.sleep(nap)
        _waited += nap


def _search_pexels(keyword: str, count: int, orientation: str) -> list[dict[str, Any]]:
    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        resp = _pexels_get(
            headers={"Authorization": api_key},
            params={"query": keyword, "orientation": orientation, "per_page": count},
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
                best = files[0]
                results.append({
                    "url": best["link"],
                    "source": "pexels",
                    "id": f"pexels:{v.get('id', '')}",
                    "page_url": v.get("url", ""),
                    "tags": "",
                    "min_dim": min(best.get("width") or 0, best.get("height") or 0),
                    "query": keyword,
                })
        return results
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Pexels error for '{keyword}': {exc}")
        return []


# ---------------------------------------------------------------------------
# Pixabay
# ---------------------------------------------------------------------------

def _search_pixabay(keyword: str, count: int, orientation: str = "vertical") -> list[dict[str, Any]]:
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
                "orientation": orientation,  # "vertical" for Shorts, "horizontal" for long-form
                "per_page": max(3, count),  # Pixabay rejects per_page < 3
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        results = []
        for h in hits:
            videos = h.get("videos", {})
            # Prefer the sharpest file: Shorts are 1080x1920, and "medium" (~720p)
            # gets upscaled and looks soft.
            chosen = next(
                (videos[k] for k in ("large", "medium", "small") if videos.get(k, {}).get("url")),
                {},
            )
            url = chosen.get("url")
            if url:
                results.append({
                    "url": url,
                    "source": "pixabay",
                    "id": f"pixabay:{h.get('id', '')}",
                    "page_url": h.get("pageURL", ""),
                    "tags": h.get("tags", ""),
                    "min_dim": min(chosen.get("width") or 0, chosen.get("height") or 0),
                    "query": keyword,
                })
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

# Selection controls for the production stock path (2026-10-25 review):
#   * no clip reused across a channel's recent videos (caller passes exclude_ids)
#   * at most MAX_CLIPS_PER_QUERY clips from any one search, so a video's
#     footage comes from several different searches instead of one
#   * the first pass takes ONE clip per search, so every script-written
#     visual query gets a clip before any search gets a second one, and the
#     returned clips stay in search order (= script order) for the renderer
#   * candidates below MIN_CLIP_DIMENSION px (short side) are skipped
#   * youtube/footage_blocklist.txt bans specific clips or terms
CANDIDATES_PER_QUERY = 12
MAX_CLIPS_PER_QUERY = 2
MIN_CLIP_DIMENSION = 540
BLOCKLIST_PATH = Path(__file__).parent / "footage_blocklist.txt"


def load_blocklist(path: Path | None = None) -> tuple[set[str], list[str]]:
    """Return (blocked clip ids, blocked terms) from the blocklist file.

    Lines are either a clip id ("pexels:123456", "pixabay:7890") or
    "term:<word or phrase>", which blocks any clip whose page URL or tags
    contain it. "pexels:100-140" blocks a run of ids, which is how one shoot is
    numbered. Blank lines and # comments are ignored.
    """
    path = path or BLOCKLIST_PATH
    ids: set[str] = set()
    terms: list[str] = []
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if line.lower().startswith("term:"):
                term = line[5:].strip().lower()
                if term:
                    terms.append(term)
            elif re.fullmatch(r"[a-z]+:\d+-\d+", line.lower()):         # one stock shoot: "pexels:100-140"
                source, span = line.lower().split(":")
                lo, hi = (int(x) for x in span.split("-"))
                if 0 <= hi - lo <= 5000:
                    ids.update(f"{source}:{i}" for i in range(lo, hi + 1))
            else:
                ids.add(line.lower())
    except OSError:
        pass
    return ids, terms


def _clip_block_reason(
    clip: dict[str, Any],
    exclude_ids: set[str],
    blocked_ids: set[str],
    blocked_terms: list[str],
    taken_ids: set[str],
    taken_urls: set[str],
) -> str | None:
    clip_id = str(clip.get("id", "")).lower()
    if clip.get("url") in taken_urls or (clip_id and clip_id in taken_ids):
        return "duplicate in this video"
    if clip_id and clip_id in blocked_ids:
        return "blocklisted clip"
    haystack = f"{clip.get('page_url', '')} {clip.get('tags', '')}".lower()
    for term in blocked_terms:
        if term in haystack:
            return f"blocklisted term '{term}'"
    min_dim = clip.get("min_dim")
    if min_dim is not None and 0 < min_dim < MIN_CLIP_DIMENSION:
        return "low resolution"
    if clip_id and clip_id in exclude_ids:
        return "used in a recent video"
    return None


_ALIKE = {w: root for root, words in {
    "phone": "phone phones smartphone smartphones cellphone cellphones mobile iphone android telephone",
    "laptop": "laptop laptops notebook macbook computer computers pc",
    "man": "man men male guy businessman boy", "woman": "woman women female lady businesswoman girl",
    "money": "money cash dollar dollars banknotes bills", "car": "car cars vehicle automobile driving driver",
    "house": "house home houses homes residential", "talk": "talking calling call conversation speaking",
    "paper": "paper papers document documents letter form bill", "type": "typing keyboard texting",
    "shop": "shop shopping store retail checkout", "restaurant": "restaurant dining diner dinner",
}.items() for w in words.split()}
_PLAIN = set("a an the of in on at to with and or for from by his her their using use close up closeup view shot video "
             "footage person people someone old new while near being".split())


def _roots(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+", (text or "").lower()):
        if len(w) > 2 and w not in _PLAIN:
            w = _ALIKE.get(w, w)
            out.add(w if len(w) < 5 else re.sub(r"(ing|ed|es|s|e)$", "", w))
    return out


def clip_fit(clip: dict[str, Any]) -> int:
    """How many of the search's words the clip's own page name or tags repeat, up to two.

    Stock search returns loose matches lower down ("man testing phone" gave a diabetes kit,
    "unlocking phone hand" a forced car door). The clip's own name tells them apart.
    """
    slug = str(clip.get("page_url", "")).rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
    return min(2, len(_roots(clip.get("query", "")) & _roots(f"{slug} {clip.get('tags', '')}")))


def fetch_footage(
    keywords: list[str],
    count: int = 8,
    orientation: str = "portrait",
    topic: str = "",
    priority_queries: list[str] | None = None,
    exclude_ids: set[str] | None = None,
    records_out: list[dict[str, Any]] | None = None,
    accept: Callable[[dict[str, Any]], str | None] | None = None,
) -> list[str]:
    """
    Fetch royalty-free stock video clips matching the given keywords.

    Tries Pexels first, falls back to Pixabay. Downloads clips to temp/footage/.

    Args:
        keywords: Search terms (e.g. extracted from script).
        count: Total number of clips to return.
        orientation: "portrait" or "landscape".
        topic: The video topic, searched as a phrase.
        priority_queries: Concrete visual searches written for this script
            (searched first, ahead of the topic and keywords).
        exclude_ids: Clip ids ("pexels:123") used in this channel's recent
            videos; skipped unless nothing else is available.
        records_out: If given, one dict per downloaded clip (id, page_url,
            query, source) is appended so the caller can log provenance.
        accept: Optional check run on every candidate; a returned string is
            the reason to skip it (applies on every pass, the last resort too).

    Returns:
        List of local file paths to downloaded clips.
    """
    FOOTAGE_DIR.mkdir(parents=True, exist_ok=True)
    exclude = {e.lower() for e in (exclude_ids or set())}
    blocked_ids, blocked_terms = load_blocklist()

    # Most specific searches first: script-written visual queries, then the
    # topic phrase, then single keywords.
    search_terms: list[str] = []
    for term in (priority_queries or []) + ([topic] if topic else []) + list(keywords):
        term = (term or "").strip()
        if term and term.lower() not in {t.lower() for t in search_terms}:
            # Skip a keyword already covered by the topic phrase, but never the topic itself.
            if (
                term in keywords
                and topic
                and term.lower() != topic.strip().lower()
                and term.lower() in topic.lower()
            ):
                continue
            search_terms.append(term)

    pools: list[list[dict[str, Any]]] = []
    loose: list[list[dict[str, Any]]] = []           # tags share no word with the search: only if all else runs out
    for kw in search_terms:
        clips = _search_pexels(kw, CANDIDATES_PER_QUERY, orientation)
        if not clips:
            other = _search_pixabay(kw, CANDIDATES_PER_QUERY, "horizontal" if orientation == "landscape" else "vertical")
            clips = [c for c in other if clip_fit(c)]
            loose.append([c for c in other if not clip_fit(c)])
        elif not any(clip_fit(c) for c in clips):      # nothing named like the search: look in the other library too
            other = _search_pixabay(kw, CANDIDATES_PER_QUERY, "horizontal" if orientation == "landscape" else "vertical")
            clips = clips + [c for c in other if clip_fit(c)]
        pools.append(sorted(clips, key=clip_fit, reverse=True))       # stable: the library's own order breaks ties
    written = [p for p, kw in zip(pools, search_terms) if kw in {(q or "").strip() for q in priority_queries or []}]

    chosen: list[dict[str, Any]] = []
    taken_ids: set[str] = set()
    taken_urls: set[str] = set()
    skipped: Counter = Counter()

    def _take(per_query_cap: int, allow_recent: bool, from_pools: list | None = None) -> None:
        for pool in from_pools if from_pools is not None else pools:
            used_here = sum(1 for c in chosen if c.get("_pool") is pool)
            for clip in pool:
                if len(chosen) >= count or used_here >= per_query_cap:
                    break
                reason = _clip_block_reason(
                    clip, set() if allow_recent else exclude, blocked_ids,
                    blocked_terms, taken_ids, taken_urls,
                ) or (accept(clip) if accept else None)
                if reason:
                    skipped[reason] += 1
                    continue
                clip = dict(clip, _pool=pool)
                chosen.append(clip)
                taken_urls.add(clip["url"])
                if clip.get("id"):
                    taken_ids.add(str(clip["id"]).lower())
                used_here += 1
            if len(chosen) >= count:
                return

    if len(written) >= 5:                            # shots written for this script, twice over, before loose keywords
        _take(1, allow_recent=False, from_pools=written)
        _take(MAX_CLIPS_PER_QUERY, allow_recent=False, from_pools=written)
    _take(1, allow_recent=False)                     # one per search first
    if len(chosen) < count:
        _take(MAX_CLIPS_PER_QUERY, allow_recent=False)
    if len(chosen) < count:      # thin results: allow more per search
        _take(count, allow_recent=False)
    if len(chosen) < count:      # last resort: reuse older clips over failing
        _take(count, allow_recent=True)
    if len(chosen) < count and any(loose):
        _take(count, allow_recent=False, from_pools=loose)
        print("[fetch_footage] WARNING: used clips whose tags do not match the search")
    if skipped:
        print(f"[fetch_footage] Skipped candidates: {dict(skipped)}")
    # Keep clips in search order (script order); later passes appended
    # extras from earlier searches at the end. sorted() is stable.
    pool_rank = {id(pool): i for i, pool in enumerate(pools)}
    chosen.sort(key=lambda c: pool_rank.get(id(c.get("_pool")), len(pools)))

    paths: list[str] = []
    for clip in chosen[:count]:
        ext = ".mp4"
        # Confirmed real defect (2026-07-15 validation render, GitHub
        # Actions run 29459845835): this filename used to be built from
        # `enumerate()`'s index, scoped to THIS call's own candidate
        # list — every SEPARATE call to fetch_footage() (one per scene,
        # for any multi-scene video) restarted that index at 0, so each
        # scene's downloaded clip silently overwrote the PREVIOUS scene's
        # file on disk at the identical path. uuid4 guarantees a unique
        # filename regardless of call count or order.
        dest = FOOTAGE_DIR / f"clip_{uuid.uuid4().hex[:12]}_{clip['source']}{ext}"
        result = _download_clip(clip["url"], dest)
        if result:
            paths.append(result)
            if records_out is not None:
                records_out.append({
                    "id": clip.get("id", ""),
                    "source": clip.get("source", ""),
                    "page_url": clip.get("page_url", ""),
                    "query": clip.get("query", ""),
                })

    print(f"[fetch_footage] Fetched {len(paths)}/{count} clips from {len({c.get('query') for c in chosen})} searches.")
    return paths


# ---------------------------------------------------------------------------
# Provenance-tracking search — additive, for youtube/v2/visual_director.py's
# Director path only. fetch_footage()/​_search_pexels()/​_search_pixabay()
# above are completely unchanged and remain what production
# (youtube/pipeline.py) calls. This section exists to answer questions the
# production path never needed to: which provider actually supplied each
# asset, what page/license applies, what query found it, and why a
# candidate was rejected — the real data behind a visual sourcing report
# (docs/v2/VISUAL_SOURCING_POLICY.md).
# ---------------------------------------------------------------------------

PEXELS_LICENSE = "Pexels License — free for commercial use, no attribution required (https://www.pexels.com/license/)"
PIXABAY_LICENSE = "Pixabay Content License — free for commercial use, no attribution required (https://pixabay.com/service/license-summary/)"

# Stock quality control (youtube/v2/compositor.py mission — the confirmed
# "DEBTOR" meme-clip finding from the compound_100mo_20yr validation
# render): a minimum acceptable resolution floor, below which a clip is
# hard-rejected rather than silently accepted at low quality.
MIN_ACCEPTABLE_HEIGHT = 1080

# Lightweight heuristic only — per the mission's own instruction not to
# attempt a perfect computer-vision moderation system in this pass. Pexels'
# free API exposes no per-clip tags or caption text, but its page_url slug
# IS real, provider-supplied descriptive text (e.g. ".../vertical-cutout-
# video-of-a-dollar-bill-5849606/" — the exact confirmed case). Checked
# against both providers' query/tags/page_url for words strongly
# correlated with baked-in-text banners, meme-compilation edits, or
# generic financial-cliché close-ups — never a hard rejection (we can't be
# certain without actually viewing the frame), always a soft flag routed
# to human review.
GENERIC_CONTENT_REVIEW_TERMS: list[str] = [
    "debtor", "debt-", "-debt", "meme", "quote-card", "infographic",
    "dollar-bill", "banknote-closeup", "cash-closeup", "money-closeup",
    "banner", "tug-of-war",
]


@dataclass
class FootageCandidate:
    provider: str          # "pexels" | "pixabay"
    download_url: str
    page_url: str          # public page for the asset — attribution/license reference
    license: str
    query: str              # the search query that surfaced this candidate
    tags: list[str] = dataclass_field(default_factory=list)  # Pixabay only — Pexels' free API doesn't expose per-clip tags
    width: Optional[int] = None
    height: Optional[int] = None
    selected: bool = False
    local_path: Optional[str] = None
    rejection_reason: Optional[str] = None
    needs_human_review: bool = False
    review_reason: Optional[str] = None


def _search_pexels_with_metadata(keyword: str, count: int, orientation: str) -> list[FootageCandidate]:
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
            files = sorted(
                v.get("video_files", []),
                key=lambda f: f.get("width", 0) * f.get("height", 0),
                reverse=True,
            )
            if files:
                results.append(FootageCandidate(
                    provider="pexels", download_url=files[0]["link"],
                    page_url=v.get("url", ""), license=PEXELS_LICENSE, query=keyword,
                    width=files[0].get("width"), height=files[0].get("height"),
                ))
        return results
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Pexels error for '{keyword}': {exc}")
        return []


def _search_pixabay_with_metadata(keyword: str, count: int) -> list[FootageCandidate]:
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        resp = requests.get(
            PIXABAY_SEARCH_URL,
            params={
                "key": api_key, "q": keyword, "video_type": "film",
                "orientation": "vertical", "per_page": count,
            },
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        results = []
        for h in hits:
            videos = h.get("videos", {})
            chosen = videos.get("medium") or videos.get("small") or videos.get("large") or {}
            url = chosen.get("url")
            if url:
                tags = [t.strip() for t in h.get("tags", "").split(",") if t.strip()]
                results.append(FootageCandidate(
                    provider="pixabay", download_url=url,
                    page_url=h.get("pageURL", ""), license=PIXABAY_LICENSE,
                    query=keyword, tags=tags,
                    width=chosen.get("width"), height=chosen.get("height"),
                ))
        return results
    except Exception as exc:  # noqa: BLE001
        print(f"[fetch_footage] Pixabay error for '{keyword}': {exc}")
        return []


def _candidate_is_excluded(candidate: FootageCandidate, exclusions: list[str]) -> Optional[str]:
    """
    Returns a rejection reason if this candidate matches an excluded term,
    else None. Checked against the query that found it and (Pixabay only)
    the provider's own tags — Pexels' free API gives no per-clip tag data,
    so Pexels candidates can only be excluded by query-level filtering
    (never issuing an excluded query in the first place), a real,
    documented limitation rather than a false guarantee.
    """
    haystack = (candidate.query + " " + " ".join(candidate.tags)).lower()
    for term in exclusions:
        if term.lower() in haystack:
            return f"matched excluded term {term!r}"
    return None


def _candidate_is_low_resolution(candidate: FootageCandidate) -> Optional[str]:
    """Hard rejection — a clip below MIN_ACCEPTABLE_HEIGHT is a real,
    measurable quality floor, not a heuristic guess. None (not rejected)
    when the provider didn't report a height at all, since that's a
    missing-data case, not a confirmed low-resolution one."""
    if candidate.height is not None and candidate.height < MIN_ACCEPTABLE_HEIGHT:
        return f"resolution {candidate.width}x{candidate.height} is below the {MIN_ACCEPTABLE_HEIGHT}p floor"
    return None


def _candidate_needs_review(candidate: FootageCandidate) -> Optional[str]:
    """
    Soft flag, never a rejection — real content moderation would require
    actually decoding and inspecting the frame, which this pass explicitly
    does not attempt. Checked against the query, tags, and (uniquely
    useful for Pexels, which exposes no tags) the page_url's own slug text
    — real provider-supplied words, not fabricated. A match here means
    "route to human review," matching this candidate against
    GENERIC_CONTENT_REVIEW_TERMS (baked-in-text banners, meme-compilation
    edits, generic financial-cliché close-ups — the confirmed "DEBTOR"
    tug-of-war clip from the compound_100mo_20yr validation render is
    exactly this pattern).
    """
    haystack = (candidate.query + " " + " ".join(candidate.tags) + " " + candidate.page_url).lower()
    for term in GENERIC_CONTENT_REVIEW_TERMS:
        if term in haystack:
            return f"matched generic-content review term {term!r}"
    return None


def _sha256_of_file(path: str) -> Optional[str]:
    import hashlib

    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:  # noqa: BLE001
        return None


_POOL_REUSE_COOLDOWN_DAYS = 3  # a pool-selected asset isn't eligible again for this role until this many days pass


def search_footage_with_provenance(
    keywords: list[str],
    count: int,
    orientation: str = "portrait",
    topic: str = "",
    exclusions: Optional[list[str]] = None,
    include_topic_as_query: bool = True,
    enforce_pre_render_qualification: bool = False,
    storage: Optional[object] = None,
    channel: Optional[str] = None,
    role: Optional[str] = None,
    topic_id: Optional[str] = None,
    topic_cluster: Optional[str] = None,
) -> list[FootageCandidate]:
    """
    Pexels-first, Pixabay-fallback — same provider order as fetch_footage()
    above, unchanged. Returns EVERY candidate considered (selected and
    rejected), each carrying real provenance (provider, page URL, license,
    query, tags where available) and, for rejected ones, why. This is the
    data a visual sourcing report is built from — never fabricated
    after the fact.

    include_topic_as_query=False (V2 Director-driven calls only —
    youtube/v2/live_generation.py) skips prepending the raw topic text as
    a search term, using ONLY the Director-curated `keywords` list. This
    is the direct fix for the confirmed defect: the raw topic string
    "what $100/month becomes after 20 years at 7%" returned a generic,
    low-quality "dollar bill" clip (containing a baked-in "DEBTOR" meme
    graphic) that the Director's curated growth-context queries would
    never have searched for. Defaults to True — legacy callers and
    existing tests of this function are unaffected.

    enforce_pre_render_qualification (NDCH Finance stop-paid-render-
    retry-loop mission, 2026-07-26): opt-in, default False so every
    existing caller/test is unaffected. When True (the Finance V2 live
    pipeline's own call site), every candidate is checked against
    asset_qualification.py's durable denylist BEFORE downloading (no
    wasted download/bandwidth on a known-bad asset), and every
    downloaded candidate's own pixels are screened before it counts as
    selected — a candidate that is REJECTED or REVIEW_REQUIRED is
    skipped, not composited, and the search moves on to the next
    candidate instead. This is the direct fix for the confirmed real
    defect: a clip with genuinely visible, readable text (a real
    multi-language calendar clip, Pexels asset 35332817) was selected,
    downloaded, composited, and paid-rendered around on two separate
    real GitHub Actions dispatches before ever being rejected — pixel
    screening previously only ran post-render, inside the Quality Gate.

    storage/channel/role/topic_id/topic_cluster (production-throughput
    fix, 2026-08-07): opt-in, additive — every existing caller/test that
    omits them is unaffected. When all of `storage`, `channel`, and
    `role` are supplied (the real Finance pipeline call site), this
    function tries youtube/v2/asset_qualification.py's
    select_from_approved_pool() FIRST, before any live provider search —
    a durable, previously-qualified asset for this exact role is
    downloaded directly and trusted without re-running the ffmpeg pixel
    screen, short-circuiting both the live search AND the re-screening
    cost. Only once the pool has nothing left eligible (or a content
    identity/checksum mismatch is found — see below) does this fall
    through to the existing live-search-and-screen loop. A newly
    APPROVED/REVIEW_REQUIRED result found via live search is still
    persisted back to the same pool (via qualify_candidate()'s own
    storage write) so it's pool-eligible on the next call.
    """
    exclusions = exclusions or []
    search_terms: list[str] = []
    if topic and include_topic_as_query:
        search_terms.append(topic)
    search_terms.extend([kw for kw in keywords if kw.lower() not in topic.lower()])
    if not search_terms:
        search_terms = keywords or []

    # NDCH Proof Engine bank-interest pilot correction mission
    # (2026-07-20), director feedback: consecutive renders of the same
    # scene purpose looked visually identical. Root cause — this loop
    # tries search_terms IN ORDER and stops once `count` results are
    # selected, so with the common count=1 call site (one candidate per
    # scene), the FIRST keyword's top hit is used almost every time,
    # regardless of how many queries the caller's pool actually contains.
    # Shuffling here (not by expanding the pool alone, which does nothing
    # at count=1) is what actually varies which clip gets picked across
    # renders. Only shuffles the ORDER search terms are tried in — every
    # term is still tried if earlier ones don't yield `count` results, so
    # existing single-keyword callers/tests (order is a no-op on a
    # 1-element list) are unaffected.
    random.shuffle(search_terms)

    per_keyword = max(1, (count + len(search_terms) - 1) // len(search_terms)) if search_terms else count

    all_candidates: list[FootageCandidate] = []
    seen_download_urls: set[str] = set()
    selected_count = 0

    if enforce_pre_render_qualification and storage is not None and channel is not None and role is not None:
        from v2.asset_qualification import select_from_approved_pool
        from v2.storage import StorageError

        pool_exclusions: list[str] = list(exclusions) if exclusions else []
        while selected_count < count:
            try:
                pool_hit = select_from_approved_pool(
                    storage, channel=channel, role=role, topic_id=topic_id,
                    topic_cluster=topic_cluster, exclusions=pool_exclusions,
                )
            except StorageError as exc:
                print(f"[fetch_footage] degraded: approved-pool lookup failed, falling back to live search: {exc}")
                break
            if pool_hit is None:
                break
            pool_exclusions.append(pool_hit.asset_id)

            dest = FOOTAGE_DIR / f"clip_{uuid.uuid4().hex[:12]}_{pool_hit.source_provider}.mp4"
            local_path = _download_clip(pool_hit.source_url, dest)
            if not local_path:
                continue  # this pool asset's source is no longer reachable — try the next-best pool candidate

            # Identity check (design law: trust a prior approval only when
            # the provider asset's actual content hasn't changed under it)
            # — cheap re-hash, not a full re-screen. A mismatch means the
            # provider swapped the file behind this asset ID; don't trust
            # the stale APPROVED verdict, fall through to a real
            # requalification of what was just downloaded instead.
            fresh_hash = _sha256_of_file(local_path)
            if pool_hit.file_hash and fresh_hash and fresh_hash != pool_hit.file_hash:
                print(f"[fetch_footage] pool asset {pool_hit.asset_id} content changed since approval — requalifying instead of trusting cache")
                from v2.asset_qualification import qualify_candidate

                qual = qualify_candidate(
                    pool_hit.source_provider, pool_hit.source_url, pool_hit.source_url, local_path,
                    storage=storage, channel=channel, role=role, topic_id=topic_id,
                )
                if qual.status != "APPROVED":
                    continue
            else:
                from datetime import timedelta

                from v2.schema import now_utc

                pool_hit.use_count += 1
                pool_hit.last_used_at = now_utc()
                pool_hit.cooldown_until = now_utc() + timedelta(days=_POOL_REUSE_COOLDOWN_DAYS)
                try:
                    storage.put_asset(pool_hit)
                except StorageError as exc:
                    print(f"[fetch_footage] degraded: could not persist pool reuse for {pool_hit.asset_id}: {exc}")

            candidate = FootageCandidate(
                provider=pool_hit.source_provider, download_url=pool_hit.source_url,
                page_url=pool_hit.source_url, license="approved_pool",
                query=f"approved_pool:{role}", selected=True, local_path=local_path,
            )
            all_candidates.append(candidate)
            selected_count += 1

    for kw in search_terms:
        if selected_count >= count:
            break
        pexels_results = _search_pexels_with_metadata(kw, per_keyword, orientation)
        provider_results = pexels_results if pexels_results else _search_pixabay_with_metadata(kw, per_keyword)

        for candidate in provider_results:
            if candidate.download_url in seen_download_urls:
                candidate.rejection_reason = "duplicate asset — already considered for this video"
                all_candidates.append(candidate)
                continue
            seen_download_urls.add(candidate.download_url)

            reason = _candidate_is_excluded(candidate, exclusions)
            if reason:
                candidate.rejection_reason = reason
                all_candidates.append(candidate)
                continue

            low_res_reason = _candidate_is_low_resolution(candidate)
            if low_res_reason:
                candidate.rejection_reason = low_res_reason
                all_candidates.append(candidate)
                continue

            if enforce_pre_render_qualification:
                from v2.asset_qualification import extract_stable_asset_id, is_denylisted, load_registry, REJECTED_ASSETS_PATH

                asset_id = extract_stable_asset_id(candidate.page_url)
                if asset_id and is_denylisted(candidate.provider, asset_id, load_registry(REJECTED_ASSETS_PATH)):
                    candidate.rejection_reason = f"denylisted asset {candidate.provider}:{asset_id} — previously confirmed to show real on-screen text/branding"
                    all_candidates.append(candidate)
                    continue

            if selected_count >= count:
                candidate.rejection_reason = "count limit reached before this candidate was needed"
                all_candidates.append(candidate)
                continue

            review_reason = _candidate_needs_review(candidate)
            if review_reason:
                candidate.needs_human_review = True
                candidate.review_reason = review_reason

            # uuid4, not len(all_candidates) — see fetch_footage()'s own
            # comment above for the confirmed real defect this fixes:
            # a per-call-local counter collides across the SEPARATE
            # calls live_generation.py now makes per hybrid/footage
            # scene, silently overwriting an earlier scene's downloaded
            # file with a later scene's before the compositor ever reads
            # it.
            dest = FOOTAGE_DIR / f"clip_{uuid.uuid4().hex[:12]}_{candidate.provider}.mp4"
            local_path = _download_clip(candidate.download_url, dest)
            if not local_path:
                candidate.rejection_reason = "download failed"
                all_candidates.append(candidate)
                continue

            if enforce_pre_render_qualification:
                from v2.asset_qualification import qualify_candidate, STATUS_APPROVED

                qual = qualify_candidate(
                    candidate.provider, candidate.page_url, candidate.download_url, local_path,
                    storage=storage, channel=channel, role=role, topic_id=topic_id,
                )
                if qual.status != STATUS_APPROVED:
                    candidate.rejection_reason = f"pre-render qualification: {qual.status} ({qual.reason})"
                    if qual.status == "REVIEW_REQUIRED":
                        candidate.needs_human_review = True
                        candidate.review_reason = qual.reason
                    all_candidates.append(candidate)
                    continue

            candidate.selected = True
            candidate.local_path = local_path
            selected_count += 1
            all_candidates.append(candidate)

    return all_candidates


if __name__ == "__main__":
    test_script = (
        "Passive income streams assets investment compound interest wealth building "
        "money habits millionaires Warren Buffett"
    )
    kws = extract_keywords(test_script, topic="passive income strategies", niche="finance")
    print(f"Keywords: {kws}")
    clips = fetch_footage(kws, count=4)
    print(f"Clips: {clips}")
