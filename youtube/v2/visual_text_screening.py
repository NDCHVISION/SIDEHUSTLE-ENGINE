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
_BAND_ROWS = 12                   # horizontal strips a frame is divided into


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
    Divides the frame into horizontal bands and measures mean edge
    intensity in each. Real printed/rendered text produces a small
    cluster of bands with much higher edge density than the frame's own
    average (the "text line" signature) — a text-free frame tends to have
    a much flatter distribution of edge intensity across bands.
    """
    gray = image.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    width, height = edges.size
    band_height = max(1, height // _BAND_ROWS)

    band_scores: list[float] = []
    for i in range(_BAND_ROWS):
        top = i * band_height
        bottom = min(height, top + band_height)
        if top >= bottom:
            continue
        band = edges.crop((0, top, width, bottom))
        pixels = list(band.getdata())
        if not pixels:
            continue
        band_scores.append(sum(pixels) / len(pixels))

    if not band_scores:
        return TextPresenceEstimate(0.0, 0, 0, False)

    overall_mean = sum(band_scores) / len(band_scores)
    # A band must clear the frame's OWN average by a wide margin to count
    # as a "text line" candidate — a fixed absolute threshold would be
    # useless across very different lighting/contrast footage. Multiplier
    # tuned against a synthetic multi-language calendar-label frame (the
    # confirmed real defect) at a realistic on-screen font size.
    threshold = overall_mean * 1.4 + 5
    high_density_bands = [s for s in band_scores if s > threshold]

    # Several bands clearing the threshold (multiple text lines, or one
    # line's ascenders/descenders splitting across adjacent bands) is a
    # stronger signal than a single spike (more likely a real-world edge —
    # a picture frame, a clock's rim). Confidence scales accordingly and
    # is capped at 1.0.
    confidence = min(1.0, len(high_density_bands) / max(3, _BAND_ROWS // 2))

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
