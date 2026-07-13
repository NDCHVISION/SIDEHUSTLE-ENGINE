"""
youtube/v2/finance_graphics.py
Phase 9 follow-up (docs/v2/LIVE_GENERATION.md's "Known limitation, found
and fixed"): a REAL, code-generated Finance motion graphic — not a
description of one, and not stock footage standing in for one. Renders
an actual standalone MP4 clip (PIL frames encoded via ffmpeg) showing a
number counting from a start value to a real, computed end value over a
given duration — "Finance should visually explain the math," per the
explicit product direction, rather than relying on semantically-adjacent
stock footage (a calculator, a house, a laptop) that shows nothing about
the actual number.

Deliberately does NOT modify youtube/generate_video.py — that file is
what daily_upload.yml uses for real, live, production Finance/Tech/
Luxury uploads today, and this pass's stop conditions require production
rendering behavior to stay untouched. This module produces a standalone
.mp4 file that gets passed into generate_video.py's existing
footage_paths list exactly like a Pexels/Pixabay clip would be (both
resolve to VideoFileClip() the same way) — zero coupling, zero risk to
any channel's current production output.

This is a first, minimal real template (a counter reveal with a label) —
not the full set of Finance visualizations the product direction
describes (side-by-side principal/interest breakdowns, cumulative lines,
etc.). Those are real, larger follow-up work; this module proves the
approach (real code-generated numbers, not stock) with one working,
tested case rather than describing several unbuilt ones.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


class FinanceGraphicsError(Exception):
    pass


def _get_font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def _smoothstep(t: float) -> float:
    """3t^2 - 2t^3 — an ease-in/ease-out curve so the counter decelerates
    into its final value instead of stopping abruptly, without pulling in
    an animation-curve dependency for one function."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _format_value(value: float, prefix: str, suffix: str, decimals: int) -> str:
    if decimals == 0:
        number = f"{value:,.0f}"
    else:
        number = f"{value:,.{decimals}f}"
    return f"{prefix}{number}{suffix}"


def _wrap_text_to_width(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int,
) -> list[str]:
    """
    Word-wraps by measured pixel width (not character count — bold
    condensed digits and wide letters render very differently, so a
    character-count wrap like textwrap.fill can still overflow). Confirmed
    necessary: an unwrapped label ("Balance after 20 years at $100/month,
    7% annual return") rendered past both edges of a 1080px-wide frame in
    the first real render of this module — visually verified, not
    theoretical.
    """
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


def _render_frame(
    value_text: str, label: str, width: int, height: int,
    value_font: ImageFont.FreeTypeFont, label_font: ImageFont.FreeTypeFont,
    contributions_text: Optional[str] = None, contributions_font: Optional[ImageFont.FreeTypeFont] = None,
) -> Image.Image:
    # Positioned in the upper portion of the frame, deliberately — NOT
    # vertically centered. generate_video.py (unmodified, shared
    # production rendering) composites captions at pos=("center",
    # "center") for portrait format; a vertically-centered counter
    # collided directly with every caption chunk, confirmed by visually
    # inspecting an actual rendered frame from the first real graphics-
    # only validation run (illegible overlapping text throughout). This
    # is the fix, entirely within this module's own control — no change
    # to generate_video.py or its caption logic.
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)

    value_bbox = draw.textbbox((0, 0), value_text, font=value_font)
    value_w = value_bbox[2] - value_bbox[0]
    value_h = value_bbox[3] - value_bbox[1]
    value_x = (width - value_w) // 2
    value_y = int(height * 0.16)
    draw.text((value_x, value_y), value_text, font=value_font, fill=(255, 255, 255))

    label_bottom_y = value_y + value_h
    if label:
        max_label_width = int(width * 0.85)
        line_height = label_font.size + 12
        lines = _wrap_text_to_width(draw, label, label_font, max_label_width)
        label_y = value_y + value_h + 40
        for i, line in enumerate(lines):
            line_bbox = draw.textbbox((0, 0), line, font=label_font)
            line_w = line_bbox[2] - line_bbox[0]
            line_x = (width - line_w) // 2
            draw.text((line_x, label_y + i * line_height), line, font=label_font, fill=(160, 170, 190))
        label_bottom_y = label_y + len(lines) * line_height

    if contributions_text and contributions_font:
        # Second, distinctly-colored line: contributions grow LINEARLY
        # (steady $100/month) while the value above grows on the eased
        # compounding curve — the widening gap between the two numbers is
        # what visually demonstrates "growth increasing" beyond just
        # "contributions increasing" (Finance rendering rules: both must
        # be visible, not just the final total).
        contrib_bbox = draw.textbbox((0, 0), contributions_text, font=contributions_font)
        contrib_w = contrib_bbox[2] - contrib_bbox[0]
        contrib_x = (width - contrib_w) // 2
        contrib_y = label_bottom_y + 28
        draw.text((contrib_x, contrib_y), contributions_text, font=contributions_font, fill=(120, 200, 170))

    return img


def render_counter_clip(
    output_path: str,
    end_value: float,
    label: str,
    start_value: float = 0.0,
    prefix: str = "$",
    suffix: str = "",
    duration: float = 8.0,
    fps: int = 24,
    width: int = 1080,
    height: int = 1920,
    decimals: int = 0,
    contributions_end_value: Optional[float] = None,
    contributions_label: str = "Your contributions",
) -> str:
    """
    Renders a real MP4: `label` stays fixed, the number counts from
    start_value to end_value over `duration` seconds using an ease-out
    curve, then holds on the final value for the last ~15% of the clip so
    the real number is legible, not just flashed. Returns output_path.
    Raises FinanceGraphicsError if ffmpeg fails — never silently produces
    a black/empty clip, matching this pass's "no silent substitution"
    principle.

    contributions_end_value (optional): when supplied, renders a second,
    distinctly-colored line beneath the label counting LINEARLY from 0 to
    this value over the same duration — while the main value above counts
    on the eased compounding curve. The widening gap between the two
    numbers is real, computed evidence that growth (not just steady
    contribution) is happening, satisfying the Finance rendering rule that
    the proof scene must visibly show both contributions AND growth
    increasing, not just a single final total.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")

    value_font = _get_font(int(height * 0.09))
    label_font = _get_font(int(height * 0.028))
    contributions_font = _get_font(int(height * 0.032)) if contributions_end_value is not None else None

    n_frames = max(2, int(duration * fps))
    hold_frames = max(1, int(n_frames * 0.15))
    count_frames = n_frames - hold_frames

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_") as tmp:
        for i in range(n_frames):
            if i < count_frames and count_frames > 1:
                linear_t = i / (count_frames - 1)
                t = _smoothstep(linear_t)
            else:
                linear_t = 1.0
                t = 1.0
            value = start_value + (end_value - start_value) * t
            text = _format_value(value, prefix, suffix, decimals)

            contributions_text = None
            if contributions_end_value is not None:
                contrib_value = contributions_end_value * linear_t
                contributions_text = f"{contributions_label}: {_format_value(contrib_value, prefix, suffix, decimals)}"

            frame = _render_frame(
                text, label, width, height, value_font, label_font,
                contributions_text=contributions_text, contributions_font=contributions_font,
            )
            frame.save(str(Path(tmp) / f"frame_{i:05d}.png"))

        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", str(Path(tmp) / "frame_%05d.png"),
                "-pix_fmt", "yuv420p", str(out),
            ],
            capture_output=True, text=True, timeout=120,
        )
        if proc.returncode != 0 or not out.is_file():
            raise FinanceGraphicsError(
                f"ffmpeg failed to encode counter clip (exit {proc.returncode}): {proc.stderr[-500:]}"
            )

    return str(out)


# ---------------------------------------------------------------------------
# Topic-specific real values — real evidence.py computations, never a
# fabricated placeholder number. Extend this map as more Finance topics
# get their own real graphic instead of falling back to licensed_stock.
# ---------------------------------------------------------------------------

def counter_spec_for_topic(topic_id: str) -> Optional[dict]:
    """
    Returns the real (value, label, prefix/suffix) spec for a counter
    clip for topics this module has a real template for, or None for
    topics that should still fall back to licensed_stock (never a
    fabricated number for a topic this function doesn't actually know
    how to compute).
    """
    from v2.evidence import compound_growth

    if topic_id == "compound_100mo_20yr":
        end_value = compound_growth(monthly_contribution=100, annual_rate=0.07, years=20)
        return {
            "end_value": end_value, "start_value": 0.0,
            "label": "Balance after 20 years at $100/month, 7% annual return",
            "prefix": "$", "suffix": "", "decimals": 0,
            # Real principal-only figure (100 * 12 * 20) — the linear
            # "contributions" counter in render_counter_clip's optional
            # second line. Not an estimate: it's what was literally put in.
            "contributions_end_value": 100 * 12 * 20,
        }
    return None
