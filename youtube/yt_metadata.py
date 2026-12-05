"""
youtube/yt_metadata.py

Clean a video's title, description and tags so YouTube's API accepts them.
Stdlib only, so it can be tested without the Google client libraries.

YouTube rejects an upload outright (invalidTitle / invalidDescription /
invalidTags) when the metadata breaks its rules:
  * "<" and ">" are not allowed in the title, description or tags
  * the title is at most 100 characters, the description 5000 bytes
  * tags together are at most 500 characters, where a tag with a space
    counts two extra (YouTube quotes it) and each comma between tags counts
"""
from __future__ import annotations

import re
from pathlib import Path as _Path

TITLE_MAX = 100
DESCRIPTION_MAX_BYTES = 5000
TAGS_MAX_CHARS = 500
SHORTS_TAG = "#Shorts"

_ANGLE = re.compile(r"[<>]")
_SPACES = re.compile(r"\s+")


def clean_title(title: str, is_short: bool = True) -> str:
    """Strip angle brackets, keep #Shorts on Shorts, fit 100 characters.

    The base title is trimmed at a word boundary so " #Shorts" is never
    cut off by the length limit.
    """
    base = _SPACES.sub(" ", _ANGLE.sub("", title or "")).strip()
    has_tag = "#shorts" in base.lower()
    suffix = f" {SHORTS_TAG}" if is_short and not has_tag else ""
    room = TITLE_MAX - len(suffix)
    if len(base) > room:
        cut = base[:room]
        if " " in cut[room // 2:]:
            cut = cut[: cut.rfind(" ")]
        base = cut.rstrip(" -:,;|")
    return (base + suffix)[:TITLE_MAX]


def clean_description(description: str) -> str:
    text = _ANGLE.sub("", description or "")
    raw = text.encode("utf-8")
    if len(raw) <= DESCRIPTION_MAX_BYTES:
        return text
    return raw[:DESCRIPTION_MAX_BYTES].decode("utf-8", errors="ignore").rstrip()


def _tag_cost(tag: str) -> int:
    return len(tag) + (2 if " " in tag else 0)


def clean_tags(tags: list[str] | str | None) -> list[str]:
    """Drop '#', angle brackets and commas, dedupe, and fit 500 characters.

    Earlier tags win: the list is kept in order and cut once the budget is
    spent, so the most specific tags (listed first) survive.
    """
    if isinstance(tags, str):
        tags = tags.split(",")
    out: list[str] = []
    seen: set[str] = set()
    used = 0
    for raw in tags or []:
        if not isinstance(raw, str):
            continue
        tag = _SPACES.sub(" ", re.sub(r"[<>,#\"]", " ", raw)).strip()
        key = tag.lower()
        if not tag or key in seen:
            continue
        cost = _tag_cost(tag) + (1 if out else 0)
        if used + cost > TAGS_MAX_CHARS:
            continue
        out.append(tag)
        seen.add(key)
        used += cost
    return out


HOOK_MAX_WORDS = 7
HOOK_MAX_CHARS = 42


def hook_card_text(on_screen_hook: str | None, title: str) -> str:
    """Text for the big card over the first ~2 s of a Short.

    The script writes a short on-screen hook (the stakes or the open
    question, a few words). Use it when it is short enough to read at a
    glance; otherwise fall back to the chosen title without hashtags.
    """
    hook = _SPACES.sub(" ", _ANGLE.sub("", on_screen_hook or "")).strip().strip('"')
    hook = re.sub(r"\s*#\w+", "", hook).strip()
    if hook and len(hook.split()) <= HOOK_MAX_WORDS and len(hook) <= HOOK_MAX_CHARS:
        return hook
    return re.sub(r"\s*#\w+", "", _ANGLE.sub("", title or "")).strip()


def keyword_filename(title: str, fallback: str = "short") -> str:
    """'Why New Cars Lose Value Instantly #Shorts' -> 'why-new-cars-lose-value-instantly.mp4'."""
    slug = re.sub(r"#\w+", "", title.lower())
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")[:80].rstrip("-")
    return f"{slug or fallback}.mp4"


# The uploaded file's name is one of the signals YouTube reads about a video,
# so every upload must carry a descriptive, keyword name taken from its title
# (keyword_filename). Owner's rule, Dec 5 2026: a bare video id, a timestamp
# or a placeholder like "final.mp4" never goes out.
_FILENAME_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does", "for", "from",
    "how", "if", "in", "into", "is", "it", "its", "of", "on", "or", "so", "than", "that", "the",
    "this", "to", "was", "what", "when", "why", "with", "you", "your",
}
_GENERIC_FILENAME_WORDS = {
    "clip", "copy", "draft", "edit", "export", "final", "finance", "joined", "lufs",
    "luxury", "orig", "out", "output", "render", "short", "shorts", "teaser", "tech", "temp",
    "test", "tmp", "untitled", "upload", "video", "vid",
}
MIN_FILENAME_WORDS = 3


def _filename_words(text: str) -> list[str]:
    text = re.sub(r"#\w+", " ", text.lower())
    return [w for w in re.findall(r"[a-z0-9]+", text)
            if len(w) >= 2 and w not in _FILENAME_STOPWORDS and not w.isdigit()]


def filename_problem(video_path: str, title: str) -> str | None:
    """Why this file name is not descriptive enough to upload, or None.

    It must be the title's keyword slug (keyword_filename) or share at least
    MIN_FILENAME_WORDS real words with the title (all of them for a shorter
    title), and must not be a YouTube id, a timestamp or a placeholder name.
    """
    stem = _Path(video_path).stem
    if _Path(video_path).name == keyword_filename(title, fallback="\0"):
        return None
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", stem) and re.search(r"[A-Z]", stem):
        return f"file name {_Path(video_path).name!r} is a video id, not a description"
    if re.search(r"\d{6,}", stem):
        return f"file name {_Path(video_path).name!r} is a timestamp or number, not a description"
    words = [w for w in _filename_words(stem) if w not in _GENERIC_FILENAME_WORDS]
    title_words = set(_filename_words(title))
    if title_words:
        need = min(MIN_FILENAME_WORDS, len(title_words))
        shared = len(set(words) & title_words)
        if shared < need:
            return (f"file name {_Path(video_path).name!r} shares {shared} of the title's words, needs {need}; "
                    f"name it {keyword_filename(title)!r}")
    elif len(set(words)) < MIN_FILENAME_WORDS:
        return f"file name {_Path(video_path).name!r} is not descriptive"
    return None
