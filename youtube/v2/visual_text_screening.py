"""
youtube/v2/visual_text_screening.py
Lightweight (non-OCR) text-presence heuristic for supporting footage —
NDCH Finance V2 Canonical Evidence Contract mission, Phase 6: "add a
lightweight text-presence detection heuristic... do not attempt a massive
OCR system in this pass."

Confirmed defect this exists to catch: a "calendar pages turning close
up" query surfaced real Pexels footage with visible multi-language
day-of-week labels ("Donnerstag / Jeudi / Jueves / Giovedì / Donderdag"),
a violation of the Text-Agnostic Supporting Visuals rule that survived
because nothing ever inspected the actual pixels of the downloaded/
rendered footage — only the search query and the provider's own tags.

Real printed or rendered text has a distinctive visual signature even
without reading it: many small, high-contrast horizontal edges packed
into a narrow band (a line of text), often repeated at regular row
intervals. This heuristic measures exactly that — local edge density in
horizontal strips of a frame — and reports a CONFIDENCE score, never a
definitive yes/no. Low-to-moderate confidence must route to human
review, not be silently accepted or silently rejected; only strong
confidence rejects outright. This is deliberately a heuristic, not OCR —
it will miss some real text and occasionally flag text-free high-contrast
imagery (a picture frame edge, a clock's rim) as a false positive. Both
failure modes are acceptable for a lightweight first pass per the
mission's own explicit scope limit.
"""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image, ImageFilter

DEFAULT_REVIEW_THRESHOLD = 0.35   # confidence at/above this routes to human review
DEFAULT_REJECT_THRESHOLD = 0.70   # confidence at/above this is strong enough to reject outright
_BAND_ROWS = 12                   # grid rows a frame is divided into
_GRID_COLS = 8                    # grid columns — catches ROTATED/diagonal text a row-only
                                   # scan smears across too many bands to register (real
                                   # defect: a real Pexels "calendar pages turning" clip
                                   # photographed at a steep angle, confirmed 2026-07-25 via
                                   # a real GitHub Actions dispatch, scored 0.0 confidence
                                   # under the original row-only scan despite clearly
                                   # readable multi-language day labels)
_REFERENCE_WIDTH = 400            # analysis is done at this width regardless of the source
                                   # image's real resolution — the threshold constants below
                                   # were implicitly tuned against ~400px-wide frames; the
                                   # same real defect above also scored 0.0 at native 4K
                                   # source resolution (2160x3840) even with the grid fix
                                   # alone, since FIND_EDGES measures absolute adjacent-pixel
                                   # intensity deltas, which shrink as the same physical text
                                   # is spread across more source pixels


@dataclass
class TextPresenceEstimate:
    confidence: float  # 0.0 (no evidence of text) .. 1.0 (strong evidence of text)
    high_density_band_count: int
    total_bands_sampled: int
    requires_human_review: bool
    method: str = "edge_density_heuristic"


def estimate_text_presence(
    image: Image.Image, review_threshold: float = DEFAULT_REVIEW_THRESHOLD,
) -> TextPresenceEstimate:
    """
    Normalizes the frame to a fixed reference width, then divides it into
    a 2D grid of blocks and measures mean edge intensity in each. Real
    printed/rendered text produces a cluster of blocks with much higher
    edge density than the frame's own average (the "text" signature) —
    a text-free frame tends to have a much flatter distribution of edge
    intensity across blocks. A 2D grid (not just horizontal bands) is
    required to catch text photographed at an angle, not just upright
    text — a row-only scan smears a diagonal line's edge energy across
    many bands instead of concentrating it in a few.

    Known, accepted tradeoff (unchanged from this heuristic's original
    design intent — see module docstring): a real-world circular object
    with a bold, high-contrast rim (a clock face) can also register a
    strong signal, since a compact ring of concentrated edge density is
    not otherwise distinguishable from text using only block-density
    statistics without shape analysis, which is out of scope for a
    lightweight, non-OCR heuristic. This routes to human review (or
    reject, at high confidence) same as any other positive result —
    it does not silently pass, which is the actual failure mode this
    heuristic exists to prevent.
    """
    if image.width > _REFERENCE_WIDTH:
        ratio = _REFERENCE_WIDTH / image.width
        image = image.resize((_REFERENCE_WIDTH, max(1, int(image.height * ratio))))

    gray = image.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    width, height = edges.size
    band_height = max(1, height // _BAND_ROWS)
    block_width = max(1, width // _GRID_COLS)

    band_scores: list[float] = []
    for i in range(_BAND_ROWS):
        top = i * band_height
        bottom = min(height, top + band_height)
        if top >= bottom:
            continue
        for j in range(_GRID_COLS):
            left = j * block_width
            right = min(width, left + block_width)
            if left >= right:
                continue
            block = edges.crop((left, top, right, bottom))
            pixels = list(block.getdata())
            if not pixels:
                continue
            band_scores.append(sum(pixels) / len(pixels))

    if not band_scores:
        return TextPresenceEstimate(0.0, 0, 0, False)

    overall_mean = sum(band_scores) / len(band_scores)
    # A block must clear the frame's OWN average by a wide margin to count
    # as a "text" candidate — a fixed absolute threshold would be useless
    # across very different lighting/contrast footage. Tuned against both
    # a synthetic multi-language calendar-label frame and the real,
    # confirmed-defect Pexels clip (all 3 sampled points), at the fixed
    # reference resolution above.
    threshold = overall_mean * 1.4 + 5
    high_density_bands = [s for s in band_scores if s > threshold]

    # A larger share of blocks clearing the threshold (more text lines/
    # glyphs, or a larger on-screen text region) is a stronger signal than
    # a handful of scattered blocks. Confidence scales accordingly and is
    # capped at 1.0.
    confidence = min(1.0, len(high_density_bands) / max(3, int(len(band_scores) * 0.10)))

    return TextPresenceEstimate(
        confidence=round(confidence, 3),
        high_density_band_count=len(high_density_bands),
        total_bands_sampled=len(band_scores),
        requires_human_review=confidence >= review_threshold,
    )


def estimate_text_presence_in_video(
    video_path: str, sample_times: list[float], review_threshold: float = DEFAULT_REVIEW_THRESHOLD,
) -> TextPresenceEstimate:
    """
    Samples `sample_times` (seconds) from a real rendered/downloaded video
    via ffmpeg and returns the HIGHEST-confidence estimate across all
    sampled frames — a footage clip only needs one frame with visible text
    to be a real defect, so the worst frame governs, not the average.
    Returns a zero-confidence estimate (never raises) if every sample
    fails to extract — matching this module's "estimate, don't block the
    pipeline on a screening tool" scope.
    """
    estimates: list[TextPresenceEstimate] = []
    with tempfile.TemporaryDirectory(prefix="text_screening_") as tmp:
        for t in sample_times:
            frame_path = Path(tmp) / f"frame_{t}.png"
            try:
                proc = subprocess.run(
                    ["ffmpeg", "-y", "-ss", str(max(0.0, t)), "-i", video_path, "-frames:v", "1", str(frame_path)],
                    capture_output=True, timeout=10,
                )
            except Exception:  # noqa: BLE001
                continue
            if proc.returncode != 0 or not frame_path.is_file():
                continue
            try:
                img = Image.open(frame_path).convert("RGB")
            except Exception:  # noqa: BLE001
                continue
            estimates.append(estimate_text_presence(img, review_threshold))

    if not estimates:
        return TextPresenceEstimate(0.0, 0, 0, False)

    return max(estimates, key=lambda e: e.confidence)
