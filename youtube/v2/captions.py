"""
youtube/v2/captions.py
V2-only caption composition. Deliberately separate from
youtube/generate_video.py's caption logic (_build_caption_clips,
_make_caption_frame) rather than modifying it — that function is legacy
production's caption path and stays untouched.

Two things generate_video.py's captions don't do that this module exists
to fix:
  1. Fixed word-count chunking ("words_per_chunk": 7) breaks mid-phrase
     wherever the count lands, not at a natural pause.
  2. A single fixed position (pos=("center", "center") for portrait) puts
     every caption in the same place regardless of what's on screen — for
     Finance's proof scenes that collides with finance_graphics.py's
     counter, which is why that module had to carve out its own
     upper-frame placement as a workaround. This module instead moves the
     CAPTION out of the way for scenes that need the upper/center frame
     clear, via an explicit caption_safe_zone per scene.

A simple, PIL-based renderer — no ImageMagick, matching the technique
generate_video.py already uses. Not a typography engine; phrase-level
wrapping and three safe-zone bands are the whole feature set this pass
needs.
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
from moviepy.editor import ImageClip
from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

# Safe-zone anchors as a fraction of frame height, plus which edge of the
# (possibly multi-line, variable-height) caption block that fraction
# anchors — never the block's top-left corner uniformly, since a tall
# wrapped block anchored by its top can overflow past the bottom of frame
# (a real bug found by visually inspecting an actual rendered frame: a
# 5-line "lower"-zone caption ran off the bottom edge). "lower" anchors by
# BOTTOM edge and grows upward; "upper" anchors by TOP edge and grows
# downward; "center" anchors by the block's vertical center.
#
# "lower" deliberately clears finance_graphics.py's counter (value text
# ends well before 40% of frame height — see docs/v2/VISUAL_SOURCING_POLICY.md
# and tests/v2/test_finance_graphics.py's own regression test for that
# number) and its bottom anchor sits above the bottom ~10% mobile-UI
# exclusion zone (TikTok/Reels-style like/share/caption-bar overlays).
SAFE_ZONE_ANCHOR = {
    "upper": ("top", 0.10),
    "center": ("center", 0.46),
    "lower": ("bottom", 0.88),
}
_TOP_MARGIN_FRACTION = 0.03
_BOTTOM_MARGIN_FRACTION = 0.97
CAPTION_MAX_WIDTH_FRACTION = 0.86  # leaves an even margin on both mobile-safe edges
# Editorial direction: shorter phrases read at a cleaner rhythm than long
# clauses that only break because they hit a word-count ceiling. Lowered
# from 10 — a real, visible difference: "Most people think $100/month is
# too small to matter." (9 words, one caption) now splits into two
# beats instead of wrapping to three lines in one block.
MAX_WORDS_PER_CHUNK = 6
MIN_WORDS_PER_CHUNK = 2  # a trailing 1-word fragment gets merged into the previous chunk

# Editorial direction: captions should support the on-screen numbers, never
# compete with them. Chunks whose window overlaps a code-generated-graphic
# scene render smaller so the graphic's own text stays the visual focus.
_SAFE_ZONE_FONT_SCALE = {"upper": 1.0, "center": 1.0, "lower": 0.8}


@dataclass
class CaptionChunk:
    text: str
    start: float
    end: float
    safe_zone: str  # "upper" | "lower" | "center"


def _get_font(size: int) -> ImageFont.FreeTypeFont:
    from pathlib import Path
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Phrase-level splitting — breaks at sentence punctuation and commas first
# (natural pauses), then caps any resulting phrase at MAX_WORDS_PER_CHUNK so
# a long clause still wraps into readable pieces instead of one giant line.
# ---------------------------------------------------------------------------

_PHRASE_SPLIT = re.compile(r"(?<=[.!?,])\s+")


def _balanced_split(words: list[str], max_per_chunk: int) -> list[list[str]]:
    """
    Splits `words` into as-even-as-possible pieces, each no longer than
    max_per_chunk — editorial direction (2026-07-16 numerical-integrity
    follow-up pass): "very short fragments occasionally feel machine
    segmented" (e.g. "is too" / "small to matter"). A greedy left-packed
    split (fixed-size chunks, remainder trailing) reliably produces an
    awkward small leftover whenever the word count doesn't divide evenly
    — 6 words at a cap of 4 becomes 4+2, not 3+3. Balancing avoids that
    orphan without changing the cap itself or reassembling long
    sentences back together.
    """
    n = len(words)
    if n <= max_per_chunk:
        return [words] if words else []
    num_chunks = -(-n // max_per_chunk)  # ceil division
    base, remainder = divmod(n, num_chunks)
    chunks: list[list[str]] = []
    idx = 0
    for i in range(num_chunks):
        size = base + (1 if i < remainder else 0)
        chunks.append(words[idx:idx + size])
        idx += size
    return chunks


def _split_into_phrases(script: str) -> list[str]:
    raw_phrases = [p.strip() for p in _PHRASE_SPLIT.split(script.strip()) if p.strip()]
    if not raw_phrases:
        return []

    phrases: list[str] = []
    for phrase in raw_phrases:
        words = phrase.split()
        for piece in _balanced_split(words, MAX_WORDS_PER_CHUNK):
            phrases.append(" ".join(piece))

    # Merge a trailing too-short fragment into the previous phrase rather
    # than leaving an awkward one-word caption on screen by itself.
    merged: list[str] = []
    for phrase in phrases:
        if merged and len(phrase.split()) < MIN_WORDS_PER_CHUNK:
            merged[-1] = f"{merged[-1]} {phrase}"
        else:
            merged.append(phrase)
    return merged


def _safe_zone_for_window(start: float, end: float, proof_windows: list[tuple[float, float]]) -> str:
    for proof_start, proof_end in proof_windows:
        overlaps = start < proof_end and end > proof_start
        if overlaps:
            return "lower"
    return "center"


# Editorial direction (item 6, review of the 2026-07-14 validation
# render): captions overlapping a numeric graphic scene get an even
# tighter word cap than the global default — during proof/hook/payoff,
# the on-screen numbers are the primary teaching layer; captions are
# secondary and should never need more than a few words to keep pace.
LOWER_ZONE_MAX_WORDS_PER_CHUNK = 4


def _resplit_for_lower_zone(chunk: "CaptionChunk") -> list["CaptionChunk"]:
    """A lower-zone chunk longer than LOWER_ZONE_MAX_WORDS_PER_CHUNK gets
    re-split into shorter pieces, its original (start, end) window
    redistributed proportionally by word count — same technique
    build_v2_captions itself uses for the top-level phrase split. Chunks
    already at or under the cap pass through unchanged (a no-op for the
    common case)."""
    words = chunk.text.split()
    if len(words) <= LOWER_ZONE_MAX_WORDS_PER_CHUNK:
        return [chunk]

    pieces = [" ".join(piece) for piece in _balanced_split(words, LOWER_ZONE_MAX_WORDS_PER_CHUNK)]
    merged: list[str] = []
    for piece in pieces:
        if merged and len(piece.split()) < MIN_WORDS_PER_CHUNK:
            merged[-1] = f"{merged[-1]} {piece}"
        else:
            merged.append(piece)

    total_duration = chunk.end - chunk.start
    word_counts = [len(p.split()) for p in merged]
    total_words = sum(word_counts)
    sub_chunks: list[CaptionChunk] = []
    cursor = chunk.start
    for piece, words_in_piece in zip(merged, word_counts):
        duration = total_duration * (words_in_piece / total_words)
        start, end = cursor, min(chunk.end, cursor + duration)
        sub_chunks.append(CaptionChunk(text=piece, start=start, end=end, safe_zone=chunk.safe_zone))
        cursor = end
    return sub_chunks


def build_v2_captions(
    script: str, total_duration: float, proof_windows: Optional[list[tuple[float, float]]] = None,
    caption_end_time: Optional[float] = None,
) -> list[CaptionChunk]:
    """
    Splits `script` into phrase-level chunks and assigns each a time slice
    proportional to its word count (a 12-word phrase gets roughly twice the
    screen time of a 6-word one, rather than every chunk getting an equal
    fixed duration regardless of length). Any chunk whose window overlaps a
    proof_windows entry gets caption_safe_zone="lower" so it never covers
    finance_graphics.py's counter; everything else gets "center". Lower-zone
    chunks longer than LOWER_ZONE_MAX_WORDS_PER_CHUNK are further re-split
    (_resplit_for_lower_zone) — shorter phrases specifically where the
    caption shares the frame with a numeric graphic.

    caption_end_time (optional): editorial direction (2026-07-17
    master-template lock pass) — "captions must end before the final
    brand card begins... do not repeat the same phrase in captions and
    branded text." A real, confirmed defect: captions previously ran
    straight through brand_close's window (just repositioned to the
    lower zone, since brand_close is also a motion_graphic scene),
    literally repeating the card's own "the systems behind money and
    wealth" subtext underneath it. Any chunk starting at or after
    caption_end_time is dropped entirely; any chunk spanning across it
    is trimmed to end exactly at the cutoff — the brand card gets to
    stand alone, captions never re-narrate what it already says.
    """
    proof_windows = proof_windows or []
    phrases = _split_into_phrases(script)
    if not phrases or total_duration <= 0:
        return []

    word_counts = [max(1, len(p.split())) for p in phrases]
    total_words = sum(word_counts)

    chunks: list[CaptionChunk] = []
    cursor = 0.0
    for phrase, words in zip(phrases, word_counts):
        duration = total_duration * (words / total_words)
        start, end = cursor, min(total_duration, cursor + duration)
        chunks.append(CaptionChunk(
            text=phrase, start=start, end=end,
            safe_zone=_safe_zone_for_window(start, end, proof_windows),
        ))
        cursor = end

    final_chunks: list[CaptionChunk] = []
    for chunk in chunks:
        if chunk.safe_zone == "lower":
            final_chunks.extend(_resplit_for_lower_zone(chunk))
        else:
            final_chunks.append(chunk)

    if caption_end_time is not None:
        clipped: list[CaptionChunk] = []
        for chunk in final_chunks:
            if chunk.start >= caption_end_time:
                continue
            if chunk.end > caption_end_time:
                chunk = CaptionChunk(text=chunk.text, start=chunk.start, end=caption_end_time, safe_zone=chunk.safe_zone)
            clipped.append(chunk)
        final_chunks = clipped

    return final_chunks


# ---------------------------------------------------------------------------
# Rendering — pure PIL, same no-ImageMagick technique as generate_video.py.
# ---------------------------------------------------------------------------

def _wrap_caption_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _render_caption_frame(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> tuple[np.ndarray, list[str], bool]:
    dummy = Image.new("RGBA", (1, 1))
    dummy_draw = ImageDraw.Draw(dummy)
    lines = _wrap_caption_text(dummy_draw, text, font, max_width)
    wrapped = "\n".join(lines)

    bbox = dummy_draw.multiline_textbbox((0, 0), wrapped, font=font, align="center")
    text_w = int(round(bbox[2] - bbox[0]))
    text_h = int(round(bbox[3] - bbox[1]))
    overflowed = text_w > max_width

    pad = 20
    img_w = max(max_width, text_w) + pad * 2
    img_h = text_h + pad * 2
    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x = (img_w - text_w) // 2
    y = pad

    draw.multiline_text((x + 3, y + 3), wrapped, font=font, fill=(0, 0, 0, 190), align="center")
    draw.multiline_text((x, y), wrapped, font=font, fill=(255, 255, 255, 255), align="center")
    return np.array(img), lines, overflowed


_DEFAULT_FONT_SIZE_HEIGHT_FRACTION = 0.029  # matches finance_graphics.py's label-font ratio


def render_caption_clips(
    chunks: list[CaptionChunk], width: int = 1080, height: int = 1920, font_size: Optional[int] = None,
) -> tuple[list[ImageClip], dict[str, Any]]:
    """
    Returns (clips, caption_layout_report). The report records, per chunk,
    the safe zone used, wrapped line count, and whether it overflowed the
    mobile-safe width — a real, inspectable artifact rather than a claim
    with nothing behind it.

    font_size defaults to a fraction of `height` (not a fixed pixel
    value) — a real bug found via an actual GH Actions run: a fixed
    default sized for 1080x1920 output, tested against a much smaller
    synthetic frame, produced a wrapped block genuinely taller than the
    whole test frame on the CI runner's font (whose metrics differ from
    the dev machine's) — no vertical clamp can fit content that is
    simply larger than the canvas. Scaling with height keeps the
    font/frame proportion (and therefore wrap behavior) consistent
    regardless of what size is requested.
    """
    base_font_size = font_size or max(12, int(height * _DEFAULT_FONT_SIZE_HEIGHT_FRACTION))
    max_width = int(width * CAPTION_MAX_WIDTH_FRACTION)
    # One font per safe zone (not per chunk) — same handful of sizes reused
    # across the whole video rather than re-loading a font file per chunk.
    fonts_by_zone = {
        zone: _get_font(max(10, int(base_font_size * scale)))
        for zone, scale in _SAFE_ZONE_FONT_SCALE.items()
    }

    clips: list[ImageClip] = []
    report_entries: list[dict[str, Any]] = []
    any_overflow = False

    for chunk in chunks:
        duration = chunk.end - chunk.start
        if duration <= 0:
            continue
        font = fonts_by_zone.get(chunk.safe_zone, fonts_by_zone["center"])
        try:
            frame, lines, overflowed = _render_caption_frame(chunk.text, font, max_width)
        except Exception as exc:  # noqa: BLE001
            report_entries.append({
                "text": chunk.text, "start": chunk.start, "end": chunk.end,
                "safe_zone": chunk.safe_zone, "error": str(exc),
            })
            continue

        block_h = frame.shape[0]
        edge, anchor_fraction = SAFE_ZONE_ANCHOR.get(chunk.safe_zone, SAFE_ZONE_ANCHOR["center"])
        anchor_y = height * anchor_fraction
        if edge == "top":
            y = anchor_y
        elif edge == "bottom":
            y = anchor_y - block_h
        else:  # "center"
            y = anchor_y - block_h / 2

        # Hard clamp — never let the block cross either margin regardless
        # of which edge it was anchored by, so a caption can't be pushed
        # off-screen at either extreme.
        unclamped_y = y
        y = max(height * _TOP_MARGIN_FRACTION, min(y, height * _BOTTOM_MARGIN_FRACTION - block_h))
        # Second, absolute clamp: a block taller than the configured safe
        # margins (confirmed on a real CI run — a different platform's
        # font metrics wrapped one more line than expected, and the
        # margin-based clamp above only bounds the TOP position, so it
        # can't by itself stop a too-tall block's BOTTOM edge from running
        # past the frame) must still never cross the actual frame
        # boundary. Prioritizes staying on-screen over strictly respecting
        # the margin fractions when the two constraints conflict.
        y = max(0.0, min(y, height - block_h))
        vertically_clamped = y != unclamped_y

        clip = (
            ImageClip(frame, ismask=False)
            .set_start(chunk.start)
            .set_duration(duration)
            .set_position(("center", int(round(y))))
        )
        clips.append(clip)
        any_overflow = any_overflow or overflowed
        report_entries.append({
            "text": chunk.text, "start": round(chunk.start, 2), "end": round(chunk.end, 2),
            "safe_zone": chunk.safe_zone, "line_count": len(lines), "lines": lines,
            "overflowed_safe_width": overflowed, "vertically_clamped": vertically_clamped,
            "block_top_px": int(round(y)), "block_bottom_px": int(round(y + block_h)),
        })

    report = {
        "total_chunks": len(chunks), "rendered_chunks": len(clips),
        "any_overflow": any_overflow, "max_safe_width_px": max_width,
        "chunks": report_entries,
    }
    return clips, report
