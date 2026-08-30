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
    # Sign goes before the prefix ("-$54,753"), not between prefix and
    # digits ("$-54,753") — a real defect caught by inspecting an actual
    # rendered frame of Decision Comparison's net-cost values, which can
    # legitimately go negative (net cost that's gone below zero means the
    # option is now a net financial gain, not a cost).
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    if decimals == 0:
        number = f"{magnitude:,.0f}"
    else:
        number = f"{magnitude:,.{decimals}f}"
    return f"{sign}{prefix}{number}{suffix}"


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


def _draw_centered_wrapped(
    draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int, y: int,
    max_width_fraction: float = 0.85, fill: tuple = (255, 255, 255), line_gap: int = 12,
) -> int:
    """Draws `text` centered, word-wrapped to max_width_fraction*width,
    starting at `y`. Returns the y-coordinate just past the last line."""
    max_width = int(width * max_width_fraction)
    line_height = font.size + line_gap
    lines = _wrap_text_to_width(draw, text, font, max_width)
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        line_w = bbox[2] - bbox[0]
        draw.text(((width - line_w) // 2, y + i * line_height), line, font=font, fill=fill)
    return y + len(lines) * line_height


def _render_frame(
    value_text: str, label: str, width: int, height: int,
    value_font: ImageFont.FreeTypeFont, label_font: ImageFont.FreeTypeFont,
    contributions_text: Optional[str] = None, contributions_font: Optional[ImageFont.FreeTypeFont] = None,
    growth_text: Optional[str] = None, growth_font: Optional[ImageFont.FreeTypeFont] = None,
    value_fill: tuple = (255, 255, 255), emphasize_growth: bool = False, locked: bool = False,
) -> Image.Image:
    """
    Draws value_text (headline number, always the balance) + label, then
    optionally contributions_text and growth_text beneath it — the same
    single layout reused for every phase of render_counter_clip's
    sequential proof animation rather than inventing a second layout:
      phases 1-2 (balance counting, then pausing) pass neither
        contributions_text nor growth_text — balance is the only thing
        on screen.
      phase 3 (contributed reveals) supplies contributions_text alone.
      phase 4 (growth reveals) supplies both, with emphasize_growth=True
        while animating and locked=True once settled — drawing a border
        around the whole number block for the final hold.
    Legacy (non-phased) callers pass both contributions_text/growth_text
    together (never one without the other) and neither emphasize_growth
    nor locked, getting the original single-continuous-animation frame.
    """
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
    block_top = int(height * 0.16)

    value_bbox = draw.textbbox((0, 0), value_text, font=value_font)
    value_w = value_bbox[2] - value_bbox[0]
    value_h = value_bbox[3] - value_bbox[1]
    draw.text(((width - value_w) // 2, block_top), value_text, font=value_font, fill=value_fill)

    label_bottom_y = block_top + value_h
    if label:
        label_bottom_y = _draw_centered_wrapped(
            draw, label, label_font, width, block_top + value_h + 40, fill=(160, 170, 190),
        )

    # Editorial direction (review of the 2026-07-14 validation render):
    # generous, deliberate gaps between the balance/contributed/growth
    # tiers so each reads as its own dedicated row rather than three
    # numbers competing in one crowded zone.
    next_y = label_bottom_y + 36
    block_bottom = next_y
    if contributions_text and contributions_font:
        # Second, distinctly-colored line: contributions grow LINEARLY
        # (steady $100/month) while the value above grows on the eased
        # compounding curve — the widening gap between the two numbers
        # is what visually demonstrates "growth increasing" beyond just
        # "contributions increasing."
        #
        # next_y MUST come from _draw_centered_wrapped's own return value,
        # not a single-line draw.textbbox estimate — confirmed via a real
        # validation render (2026-07-14) that "Your contributions: $X"
        # wraps to two lines at real frame widths/font sizes, and a
        # single-line height estimate under-advances next_y by a full
        # line, drawing the growth line almost directly on top of
        # contributions' second line (illegible overlap, not a subtle
        # misalignment — confirmed by extracting and viewing the actual
        # frame).
        next_y = _draw_centered_wrapped(draw, contributions_text, contributions_font, width, next_y, fill=(120, 200, 170))
        next_y += 30
        block_bottom = next_y

    if growth_text and growth_font:
        # Third line, explicitly naming the relationship the editorial
        # direction asks for: Balance = Contributions + Growth. Shown as
        # its own labeled number so the video teaches WHY the ending
        # balance exists, not just what it is. emphasize_growth (phase 2
        # only) draws it larger/brighter for the moment it first appears,
        # distinguishing "growth separating from contributions" from the
        # settled phase-3 hold.
        growth_fill = (255, 225, 140) if emphasize_growth else (230, 190, 110)
        growth_font_use = growth_font
        if emphasize_growth and hasattr(growth_font, "path"):
            growth_font_use = ImageFont.truetype(growth_font.path, int(growth_font.size * 1.25))
        block_bottom = _draw_centered_wrapped(draw, growth_text, growth_font_use, width, next_y, fill=growth_fill)

    if locked:
        # A visible "locked in" signal — a border framing the whole
        # number block — for the held final phase, distinguishing it from
        # phase 2's mid-animation appearance of the same three numbers.
        pad = 24
        draw.rectangle(
            [pad, block_top - pad, width - pad, block_bottom + pad // 2],
            outline=(230, 190, 110), width=3,
        )

    return img


def _render_equation_frame(
    width: int, height: int,
    contributions_text: Optional[str], contributions_font: Optional[ImageFont.FreeTypeFont],
    growth_text: Optional[str], growth_font: Optional[ImageFont.FreeTypeFont], emphasize_growth: bool,
    balance_text: Optional[str], balance_font: Optional[ImageFont.FreeTypeFont],
    locked: bool, balance_alpha: float = 1.0, growth_crossed_contributions: bool = False,
    contributions_qualifier: Optional[str] = None, growth_qualifier: Optional[str] = None,
) -> Image.Image:
    """
    Proof's real teaching moment — editorial direction (2026-07-16 final
    lock pass): "the viewer should not merely remember the ending
    balance. The viewer should understand that the investment growth
    exceeded the amount contributed." Unlike _render_frame (balance
    always first/biggest, contributions/growth as smaller supporting
    lines below it), this layout builds the argument in the order the
    viewer should absorb it — contributed (small, settled) -> growth
    (medium, separating) -> FINAL BALANCE (large, gold, dominant, the
    conclusion of the equation) — so the final balance is what the
    viewer is left holding at the end, not what they see first.

    balance_text must ALWAYS be the exact, final, correct total (never a
    partial count) — numerical-integrity fix (2026-07-16 follow-up pass):
    a real bug, caught by the user watching the actual render, where
    balance independently counted up on its own curve while contributed
    and growth already sat at their settled totals, so mid-animation the
    frame displayed a balance that did not equal contributed + growth
    (e.g. contributed $24,000 + growth $28,093 shown alongside a balance
    still mid-count at $39,753 — a real, visible contradiction). Balance
    now only ever fades in (via balance_alpha) at its one true value;
    the number itself never changes.

    growth_crossed_contributions (2026-07-17 master-template lock pass,
    "phase C — growth overtakes total contributions"): once growth's own
    live count-up value passes contributions_end_value — a real,
    mathematically genuine moment since final growth ($28,093) exceeds
    final contributions ($24,000) — the growth line switches to an even
    brighter crossover tone, a distinct visual marker for "what
    compounding added just passed what you put in," on top of (not
    instead of) the existing emphasized-while-animating treatment.

    contributions_qualifier / growth_qualifier (2026-07-17
    master-template lock pass, "clarify intermediate states"): an
    optional "SO FAR" marker for a still-animating (not yet final) line,
    rendered as its OWN guaranteed-single-line smaller caption beneath
    the value — never folded into the main value's wrapped text. Folding
    it in was tried first and rejected: word-wrap has no concept of
    keeping "SO FAR" together, so depending on how many digits the
    in-progress number happened to have, it could split awkwardly
    mid-phrase ("...ADDED $27,713 SO" / "FAR"), confirmed by direct
    rendering. A separate fixed line never has this failure mode.
    """
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)
    block_top = int(height * 0.22)

    y = block_top
    block_bottom = y

    if contributions_text and contributions_font:
        y = _draw_centered_wrapped(draw, contributions_text, contributions_font, width, y, fill=(220, 222, 232))
        if contributions_qualifier and hasattr(contributions_font, "path"):
            qualifier_font = ImageFont.truetype(contributions_font.path, int(contributions_font.size * 0.6))
            y += 6
            y = _draw_centered_wrapped(draw, contributions_qualifier, qualifier_font, width, y, fill=(150, 155, 175))
        y += 28
        block_bottom = y

    if growth_text and growth_font:
        if growth_crossed_contributions:
            fill = (255, 250, 210)
        elif emphasize_growth:
            fill = (255, 225, 140)
        else:
            fill = (230, 190, 110)
        font_use = growth_font
        if emphasize_growth and hasattr(growth_font, "path"):
            font_use = ImageFont.truetype(growth_font.path, int(growth_font.size * 1.15))
        y = _draw_centered_wrapped(draw, growth_text, font_use, width, y, fill=fill)
        if growth_qualifier and hasattr(growth_font, "path"):
            qualifier_font = ImageFont.truetype(growth_font.path, int(growth_font.size * 0.55))
            y += 6
            y = _draw_centered_wrapped(draw, growth_qualifier, qualifier_font, width, y, fill=(200, 175, 120))
        y += 34
        block_bottom = y

    if balance_text and balance_font:
        # Same "Telemetry Gold" as growth's settled color, deliberately —
        # editorial direction (2026-07-16 final lock pass): "Telemetry
        # Gold for growth and final payoff." The final balance is
        # distinguished from growth by SIZE (balance_font is the
        # largest, most dominant type on screen), not by a different hue.
        # balance_alpha fades the reveal in — the NUMBER is always exact.
        color = (230, 190, 110)
        fill = tuple(int(c * balance_alpha) for c in color)
        block_bottom = _draw_centered_wrapped(draw, balance_text, balance_font, width, y, fill=fill)

    if locked:
        # The final "equation locking into place" signal — a border
        # framing the whole block once contributed + growth + final
        # balance are all settled and no longer animating. Held for the
        # majority of this phase (editorial direction, priority #2:
        # "hold the final equation on screen long enough to register...
        # do not rush the payoff"), not just a brief tail.
        pad = 24
        draw.rectangle(
            [pad, block_top - pad, width - pad, block_bottom + pad // 2],
            outline=(230, 190, 110), width=3,
        )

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
    contributions_label: str = "You contributed",
    growth_label: str = "Growth",
    phase_boundaries: Optional[tuple[float, float]] = None,
) -> str:
    """
    Renders a real MP4: `label` stays fixed, the number counts from
    start_value to end_value over `duration` seconds using an ease-out
    curve, then holds on the final value for the last ~15% of the clip so
    the real number is legible, not just flashed. Returns output_path.
    Raises FinanceGraphicsError if ffmpeg fails — never silently produces
    a black/empty clip, matching this pass's "no silent substitution"
    principle.

    Editorial terminology (review of the 2026-07-14 validation render —
    the animated total must never be ambiguously labeled): the headline
    `value_text`/`label` pair is BALANCE (total account value at that
    moment); `contributions_label` (default "You contributed") is the
    amount actually deposited — never confused with the balance;
    `growth_label` (default "Growth") is balance minus contributed
    principal, computed fresh each frame, never a separately-tracked
    number that could drift out of sync.

    contributions_end_value (optional): when supplied, renders a second,
    distinctly-colored line beneath the label counting LINEARLY from 0 to
    this value over the same duration — while the main value above counts
    on the eased compounding curve. The widening gap between the two
    numbers is real, computed evidence that growth (not just steady
    contribution) is happening.

    When contributions_end_value is supplied, a THIRD line is also
    rendered — "{growth_label}: $X", computed as end_value -
    contributions_end_value at each frame's own t (never a separately-
    animated, potentially inconsistent number) — making the relationship
    explicit: Balance =
    Contributions + Growth, all three numbers visible at once.

    phase_boundaries (optional, requires contributions_end_value): a
    (p1, p2) fraction pair splitting the clip into three sequential
    teaching beats — editorial direction (2026-07-16 final lock pass):
    "the viewer should not merely remember the ending balance. The viewer
    should understand that the investment growth exceeded the amount
    contributed." Renders via _render_equation_frame, not _render_frame —
    a deliberately different hierarchy where the final balance is what
    the viewer is left holding at the end, not what leads the frame:
      1 (0 -> p1)   — CONTRIBUTIONS accumulate: the contributions line
                       counts up from 0 to contributions_end_value,
                       alone. Nothing else on screen yet.
      2 (p1 -> p2)  — GROWTH separates: contributions hold at their
                       final value (settled, small, bone/white) while
                       the growth line counts up from 0 to (end_value -
                       contributions_end_value) below it, emphasized
                       (brighter/larger) while animating.
      3 (p2 -> 1.0) — the FINAL EQUATION locks into place: contributions
                       and growth both hold settled above, while the
                       final balance line — `label`, e.g. "FINAL
                       BALANCE" — fades in at its one true value (the
                       exact end_value, NEVER a partial count — a real
                       bug once existed here where balance animated
                       independently and briefly displayed a number that
                       didn't equal the already-settled contributed +
                       growth sum) in the largest, gold, dominant type on
                       screen, then locks with a bordered hold for the
                       remaining ~80% of this phase — a deliberately long
                       hold so the equation registers, not a brief tail.
    When omitted (default), renders the original single continuous
    animation via _render_frame — every non-proof caller is unaffected.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")
    if phase_boundaries is not None and contributions_end_value is None:
        raise FinanceGraphicsError("phase_boundaries requires contributions_end_value to be set")

    value_font = _get_font(int(height * 0.09))
    label_font = _get_font(int(height * 0.028))
    contributions_font = _get_font(int(height * 0.032)) if contributions_end_value is not None else None
    growth_font = _get_font(int(height * 0.032)) if contributions_end_value is not None else None

    eq_contrib_font = _get_font(int(height * 0.036)) if phase_boundaries is not None else None
    eq_growth_font = _get_font(int(height * 0.044)) if phase_boundaries is not None else None
    eq_balance_font = _get_font(int(height * 0.072)) if phase_boundaries is not None else None

    n_frames = max(2, int(duration * fps))
    hold_frames = max(1, int(n_frames * 0.15))
    count_frames = n_frames - hold_frames

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_") as tmp:
        for i in range(n_frames):
            frame_fraction = i / (n_frames - 1) if n_frames > 1 else 1.0

            if phase_boundaries is not None:
                p1, p2 = phase_boundaries
                growth_final = end_value - contributions_end_value
                emphasize_growth = False
                growth_crossed_contributions = False
                locked = False
                growth_text = None
                growth_qualifier = None
                balance_text = None
                balance_alpha = 1.0

                # Phase 1: contributions count up alone, completing
                # entirely within [0, p1] — settled before growth ever
                # appears, so the viewer tracks exactly one number first.
                # Editorial direction (2026-07-17 master-template lock
                # pass, "clarify intermediate states"): while still
                # counting (not yet the final total), a "SO FAR"
                # qualifier — rendered as its own separate, guaranteed
                # single line by _render_equation_frame, never folded
                # into the wrapped value text — makes clear a paused/
                # screenshotted frame is not the final contributed
                # figure. Dropped the instant it settles.
                contrib_settled = frame_fraction >= p1
                contrib_t = _smoothstep(min(1.0, frame_fraction / p1)) if p1 > 0 else 1.0
                contrib_value = contributions_end_value * contrib_t
                contributions_text = f"{contributions_label} {_format_value(contrib_value, prefix, suffix, decimals)}"
                contributions_qualifier = None if contrib_settled else "SO FAR"

                if frame_fraction >= p1:
                    # Phase 2: growth separates over [p1, p2], emphasized
                    # while animating; stays settled (correct final
                    # value, normal color) for the rest of the clip once
                    # this phase completes — phase 3 never re-animates it.
                    growth_span = max(1e-9, p2 - p1)
                    growth_t = _smoothstep(min(1.0, (frame_fraction - p1) / growth_span))
                    growth_value = growth_final * growth_t
                    emphasize_growth = frame_fraction < p2
                    growth_text = f"{growth_label} {_format_value(growth_value, prefix, suffix, decimals)}"
                    growth_qualifier = "SO FAR" if emphasize_growth else None
                    # "Phase C" (2026-07-17 master-template lock pass): the
                    # real, mathematically genuine moment growth's own
                    # live value passes what was contributed — marked with
                    # a distinct brighter tone, not a new animation phase.
                    growth_crossed_contributions = emphasize_growth and growth_value >= contributions_end_value

                if frame_fraction >= p2:
                    # Phase 3: the final balance appears over [p2, 1.0] —
                    # the equation's conclusion. Numerical-integrity fix
                    # (2026-07-16 follow-up pass): balance is ALWAYS the
                    # exact end_value here, never a partial count — by
                    # this point contributions and growth are already
                    # fully settled to their own final totals, so any
                    # value other than their exact sum would be a real,
                    # visible contradiction (a bug a user actually caught
                    # in a real render). Only its reveal fades in
                    # (balance_alpha), never the number itself. The reveal
                    # is brief; the locked hold — priority #2: "hold the
                    # final equation on screen long enough to register...
                    # do not rush the payoff" — takes the rest of this
                    # phase, comfortably exceeding the requested 1.5-2s
                    # minimum in any real proof-scene duration.
                    balance_span = max(1e-9, 1.0 - p2)
                    reveal_span = balance_span * 0.2
                    reveal_t = min(1.0, (frame_fraction - p2) / reveal_span) if reveal_span > 0 else 1.0
                    balance_alpha = _smoothstep(reveal_t)
                    balance_text = f"{label} {_format_value(end_value, prefix, suffix, decimals)}"
                    lock_point = p2 + reveal_span
                    locked = frame_fraction >= lock_point

                frame = _render_equation_frame(
                    width, height,
                    contributions_text, eq_contrib_font,
                    growth_text, eq_growth_font, emphasize_growth,
                    balance_text, eq_balance_font,
                    locked, balance_alpha, growth_crossed_contributions,
                    contributions_qualifier, growth_qualifier,
                )
            else:
                if i < count_frames and count_frames > 1:
                    linear_t = i / (count_frames - 1)
                    t = _smoothstep(linear_t)
                else:
                    linear_t = 1.0
                    t = 1.0
                value = start_value + (end_value - start_value) * t
                text = _format_value(value, prefix, suffix, decimals)

                contributions_text = None
                growth_text = None
                if contributions_end_value is not None:
                    # Legacy (non-phased) behavior, unchanged: contributions
                    # grow linearly across the whole clip alongside balance's
                    # eased curve, growth shown throughout at normal color.
                    contrib_value = contributions_end_value * linear_t
                    contributions_text = f"{contributions_label} {_format_value(contrib_value, prefix, suffix, decimals)}"
                    growth_value = value - contrib_value
                    growth_text = f"{growth_label} {_format_value(growth_value, prefix, suffix, decimals)}"

                frame = _render_frame(
                    text, label, width, height, value_font, label_font,
                    contributions_text=contributions_text, contributions_font=contributions_font,
                    growth_text=growth_text, growth_font=growth_font,
                    emphasize_growth=False, locked=False,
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
# Hook reveal — editorial direction (creative-direction pass, not a new
# subsystem): "the first second should immediately communicate the
# tension" via a stacking numeric reveal ($100/MONTH -> 20 YEARS ->
# $52,093), replacing generic cloud footage for the hook beat. Reuses this
# module's existing PIL-frames-then-ffmpeg technique — no new rendering
# approach, just a second real template alongside render_counter_clip.
# ---------------------------------------------------------------------------

def _render_hook_reveal_frame(
    stages: list[dict], revealed_count: int, fade_t: float, width: int, height: int,
    stage_font: ImageFont.FreeTypeFont, final_font: ImageFont.FreeTypeFont,
) -> Image.Image:
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)

    visible = stages[:revealed_count]
    if not visible:
        return img

    # "Final" (gold, larger — the payoff) is the true LAST stage of the
    # whole sequence, never just whichever stage happens to be newest in
    # this particular frame — a real bug caught by rendering an actual
    # frame: with only stage 1 visible, idx==len(visible)-1 was trivially
    # true for it too, so "$100/MONTH" rendered oversized and gold on its
    # own reveal instead of staying plain until the true payoff arrives.
    final_stage_index = len(stages) - 1
    newest_index = len(visible) - 1  # the stage revealed most recently in THIS frame — gets the fade-in

    # Word-wrap every stage's text to the frame width, the same way every
    # other clip in this module does (_wrap_text_to_width) — a real defect
    # confirmed by an actual rendered frame (2026-07-16 validation render):
    # this function used to draw each stage as one unwrapped line, which
    # was never an issue for hook's short stages ("$100/MONTH", "20
    # YEARS") but ran off both edges of the frame, illegibly, once this
    # same mechanism was reused for payoff's longer stages ("FINAL BALANCE
    # $52,093" rendered as just "L BALANCE $5", cut off on both sides).
    max_width = int(width * 0.85)

    def _line_gap_for(font: ImageFont.FreeTypeFont) -> int:
        return int(font.size * 0.15)

    # Measure each visible stage's wrapped line count first so the whole
    # stack can be vertically centered as a group, not pinned to a fixed
    # offset that would drift as fewer/more stages are revealed.
    connector = "↓"  # a single down-arrow between stacked stages
    line_gap = int(height * 0.02)
    stage_lines: list[list[str]] = []
    block_heights = []
    for idx, stage in enumerate(visible):
        font = final_font if idx == final_stage_index else stage_font
        lines = _wrap_text_to_width(draw, stage["text"], font, max_width)
        stage_lines.append(lines)
        block_heights.append(len(lines) * (font.size + _line_gap_for(font)))

    connector_bbox = draw.textbbox((0, 0), connector, font=stage_font)
    connector_h = connector_bbox[3] - connector_bbox[1]
    total_h = sum(block_heights) + line_gap * 2 * max(0, len(visible) - 1) + connector_h * max(0, len(visible) - 1)
    y = (height - total_h) // 2

    for idx, stage in enumerate(visible):
        is_final = idx == final_stage_index
        is_newest = idx == newest_index
        font = final_font if is_final else stage_font
        # The most-recently-revealed stage fades in; earlier (already
        # accumulated) stages stay fully opaque so the stack reads as
        # accumulating evidence, not a distracting simultaneous flicker.
        alpha = int(255 * fade_t) if is_newest else 255
        color = (255, 214, 120) if is_final else (255, 255, 255)
        fill = tuple(int(c * (alpha / 255)) for c in color)

        line_height = font.size + _line_gap_for(font)
        for line in stage_lines[idx]:
            bbox = draw.textbbox((0, 0), line, font=font)
            text_w = bbox[2] - bbox[0]
            x = (width - text_w) // 2
            draw.text((x, y), line, font=font, fill=fill)
            y += line_height
        y += line_gap

        if idx < len(visible) - 1:
            conn_bbox = draw.textbbox((0, 0), connector, font=stage_font)
            conn_w = conn_bbox[2] - conn_bbox[0]
            conn_x = (width - conn_w) // 2
            draw.text((conn_x, y), connector, font=stage_font, fill=(140, 150, 170))
            y += connector_h + line_gap

    return img


def render_hook_reveal_clip(
    output_path: str,
    stages: list[dict],
    duration: float = 4.0,
    fps: int = 24,
    width: int = 1080,
    height: int = 1920,
) -> str:
    """
    Renders a real MP4: each stage in `stages` (a list of {"text": str}
    dicts, in reveal order) appears in sequence and stacks with the ones
    before it, connected by a down-arrow, so by the end of the clip the
    full premise is visible at once — "$100/MONTH ↓ 20 YEARS ↓ $52,093" —
    before the narration finishes its first sentence. The final stage is
    rendered larger and in an accent color as the payoff. Raises
    FinanceGraphicsError if ffmpeg fails, matching render_counter_clip's
    no-silent-failure contract.

    Timing (2026-07-17 final template correction): stages do NOT claim
    equal slices of the timeline. The final (already-complete) stage
    holds for a much larger share (FINAL_STAGE_HOLD_FRACTION) — "align
    the narration and proof graphic timing so [a concluding phrase] only
    appears when the final state is displayed." An equal-thirds split
    previously gave the final settled stack only ~1.1s of hold at hook's
    typical ~3.4s duration, confirmed too brief watching a real render —
    narration referencing the outcome ("after 20 years") often landed
    after the cut to the next scene, over content that hadn't caught up
    yet. A much longer final hold is the same "hold long enough to
    register" principle already applied to proof's own final equation;
    it cannot guarantee frame-perfect sync with arbitrary generated
    narration, but it substantially widens the real overlap window.
    Each stage's own fade-in window is also shorter than before
    (FADE_FRACTION) — "shorten the near-black transition slightly" — so
    text appears sooner rather than lingering near-black at reveal.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")
    if not stages:
        raise FinanceGraphicsError("stages must be a non-empty list")

    stage_font = _get_font(int(height * 0.05))
    final_font = _get_font(int(height * 0.075))

    # Real defect found by inspecting an actual rendered frame (System
    # Explanation pilot, 2026-07-20): with 4+ stages, the fully-accumulated
    # stack at these fixed font sizes (tuned for 2-3 short Calculation/
    # Decision Comparison stages) grew tall enough to visually collide with
    # captions.py's "lower" safe zone, which documents its own assumption
    # that graphic text "ends well before 40% of frame height." Rather than
    # shrink unconditionally (softening the already-validated 2-3-stage
    # clips for no reason), measure the worst case — every stage revealed
    # at once, which is the frame every clip ends on — and only shrink
    # enough to keep that worst case within the safe region.
    SAFE_STACK_HEIGHT_FRACTION = 0.55
    MIN_FONT_SHRINK = 0.55  # never shrink below this — stay legible

    def _measure_stack_height(sf: ImageFont.FreeTypeFont, ff: ImageFont.FreeTypeFont) -> int:
        measuring_draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        max_w = int(width * 0.85)
        line_gap = int(height * 0.02)
        block_heights = []
        for idx, stage in enumerate(stages):
            font = ff if idx == len(stages) - 1 else sf
            lines = _wrap_text_to_width(measuring_draw, stage["text"], font, max_w)
            block_heights.append(len(lines) * (font.size + int(font.size * 0.15)))
        connector_bbox = measuring_draw.textbbox((0, 0), "↓", font=sf)
        connector_h = connector_bbox[3] - connector_bbox[1]
        return (
            sum(block_heights)
            + line_gap * 2 * max(0, len(stages) - 1)
            + connector_h * max(0, len(stages) - 1)
        )

    worst_case_total_h = _measure_stack_height(stage_font, final_font)
    safe_height = height * SAFE_STACK_HEIGHT_FRACTION
    if worst_case_total_h > safe_height > 0:
        shrink = max(MIN_FONT_SHRINK, safe_height / worst_case_total_h)
        stage_font = _get_font(max(1, int(height * 0.05 * shrink)))
        final_font = _get_font(max(1, int(height * 0.075 * shrink)))

    n_frames = max(2, int(duration * fps))
    n_stages = len(stages)

    FINAL_STAGE_HOLD_FRACTION = 0.5
    FADE_FRACTION = 0.15

    if n_stages == 1:
        stage_frame_counts = [n_frames]
    else:
        final_frames = max(1, int(n_frames * FINAL_STAGE_HOLD_FRACTION))
        remaining_frames = max(n_stages - 1, n_frames - final_frames)
        per_earlier_stage = remaining_frames // (n_stages - 1)
        stage_frame_counts = [per_earlier_stage] * (n_stages - 1)
        stage_frame_counts.append(n_frames - sum(stage_frame_counts))

    cumulative_frames = []
    running_total = 0
    for count in stage_frame_counts:
        running_total += count
        cumulative_frames.append(running_total)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_hook_") as tmp:
        for i in range(n_frames):
            stage_index = next(idx for idx, boundary in enumerate(cumulative_frames) if i < boundary)
            revealed_count = stage_index + 1
            stage_start = cumulative_frames[stage_index - 1] if stage_index > 0 else 0
            frame_within_stage = i - stage_start
            fade_frames = max(1, int(stage_frame_counts[stage_index] * FADE_FRACTION))
            fade_t = min(1.0, frame_within_stage / fade_frames) if fade_frames > 0 else 1.0

            frame = _render_hook_reveal_frame(
                stages, revealed_count, fade_t, width, height, stage_font, final_font,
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
                f"ffmpeg failed to encode hook reveal clip (exit {proc.returncode}): {proc.stderr[-500:]}"
            )

    return str(out)


_BRAND_CLOSE_BACKGROUND = (10, 12, 18)
_BRAND_CLOSE_ACCENT = (230, 190, 110)


def render_brand_close_clip(
    output_path: str,
    text: str = "NDCH Finance",
    subtext: str = "the systems behind money and wealth",
    duration: float = 2.0,
    fps: int = 24,
    width: int = 1080,
    height: int = 1920,
) -> str:
    """
    Renders a real, restrained branded close card — editorial direction
    (item 9's CTA beat): "restrained branded close, no overselling,
    natural continuation of the reel," not a new visual event competing
    with the payoff that precedes it. Deliberately minimal: a centered
    wordmark and a short subtext, on the same fixed dark background every
    other finance_graphics.py clip uses, with a brief fade-in (not a
    fully static single frame — real, if subtle, motion) then a hold.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")

    text_font = _get_font(int(height * 0.045))
    subtext_font = _get_font(int(height * 0.026))

    n_frames = max(2, int(duration * fps))
    fade_frames = max(1, int(n_frames * 0.35))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_brand_") as tmp:
        for i in range(n_frames):
            fade_t = _smoothstep(min(1.0, i / fade_frames)) if fade_frames > 0 else 1.0
            text_fill = tuple(
                int(bg + (fg - bg) * fade_t) for bg, fg in zip(_BRAND_CLOSE_BACKGROUND, _BRAND_CLOSE_ACCENT)
            )
            subtext_fill = tuple(
                int(bg + (fg - bg) * fade_t) for bg, fg in zip(_BRAND_CLOSE_BACKGROUND, (160, 170, 190))
            )

            img = Image.new("RGB", (width, height), _BRAND_CLOSE_BACKGROUND)
            draw = ImageDraw.Draw(img)
            y = int(height * 0.44)
            y = _draw_centered_wrapped(draw, text, text_font, width, y, fill=text_fill)
            _draw_centered_wrapped(draw, subtext, subtext_font, width, y + 16, fill=subtext_fill)
            img.save(str(Path(tmp) / f"frame_{i:05d}.png"))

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
                f"ffmpeg failed to encode brand close clip (exit {proc.returncode}): {proc.stderr[-500:]}"
            )

    return str(out)


# ---------------------------------------------------------------------------
# Decision Comparison family (Phase 6, NDCH Finance V2 Proof Architecture
# mission) — Comparison Panel + Cumulative Cost Line + Break-Even Marker,
# combined into one scene exactly as documented in
# docs/v2/finance/FINANCE_PROOF_ARCHITECTURE.md's Decision Comparison scene
# grammar. Reuses this module's existing PIL-frames-then-ffmpeg technique
# and its existing helpers (_get_font, _draw_centered_wrapped,
# _wrap_text_to_width, _smoothstep, _format_value) — no new rendering
# approach, the same discipline render_hook_reveal_clip followed when it
# was added alongside render_counter_clip.
# ---------------------------------------------------------------------------

_COMPARISON_WINNER_COLOR = (230, 190, 110)   # Telemetry Gold — matches locked payoff/growth color
_COMPARISON_OTHER_COLOR = (220, 222, 232)    # Bone White — matches locked baseline color
_COMPARISON_AXIS_COLOR = (70, 76, 92)
_COMPARISON_BREAKEVEN_COLOR = (255, 250, 210)  # matches the locked "crossover" gold


def _draw_comparison_panel(
    draw: ImageDraw.ImageDraw, width: int, y: int,
    option_a_label: str, option_a_text: str, option_b_label: str, option_b_text: str,
    label_font: ImageFont.FreeTypeFont, value_font: ImageFont.FreeTypeFont,
    winner: Optional[str],  # "a" | "b" | None
) -> int:
    """
    Two columns, side by side — never more than two (a third or more is
    Criteria Matrix's job, not Comparison Panel's, per
    FINANCE_PROOF_ARCHITECTURE.md's prohibited-misuse note). The winning
    side (lower net cost) renders in Telemetry Gold; the other in Bone
    White — reusing the exact colors _render_equation_frame already
    established for "this is the number that matters" vs. baseline.
    """
    col_width = width // 2
    a_fill = _COMPARISON_WINNER_COLOR if winner == "a" else _COMPARISON_OTHER_COLOR
    b_fill = _COMPARISON_WINNER_COLOR if winner == "b" else _COMPARISON_OTHER_COLOR

    bottoms = []
    for col_index, (label, value_text, fill) in enumerate(
        [(option_a_label, option_a_text, a_fill), (option_b_label, option_b_text, b_fill)]
    ):
        col_x0 = col_index * col_width
        label_bbox = draw.textbbox((0, 0), label, font=label_font)
        label_w = label_bbox[2] - label_bbox[0]
        draw.text((col_x0 + (col_width - label_w) // 2, y), label, font=label_font, fill=(160, 170, 190))

        value_lines = _wrap_text_to_width(draw, value_text, value_font, int(col_width * 0.9))
        line_height = value_font.size + 10
        value_y = y + label_font.size + 20
        for line in value_lines:
            bbox = draw.textbbox((0, 0), line, font=value_font)
            line_w = bbox[2] - bbox[0]
            draw.text((col_x0 + (col_width - line_w) // 2, value_y), line, font=value_font, fill=fill)
            value_y += line_height
        bottoms.append(value_y)

    return max(bottoms)


def _draw_cost_line_chart(
    draw: ImageDraw.ImageDraw, chart_rect: tuple[int, int, int, int],
    years: list[float], series_a: list[float], series_b: list[float],
    sweep_fraction: float, color_a: tuple, color_b: tuple,
    breakeven_year: Optional[float], breakeven_alpha: float,
    label_font: ImageFont.FreeTypeFont,
) -> None:
    """
    Draws both cumulative-cost series as polylines within chart_rect,
    revealing only the portion up to sweep_fraction * max(years) — a
    left-to-right "drawing itself in" reveal, the Cumulative Cost Line
    module's defining animation behavior. Once the sweep passes
    breakeven_year, draws a vertical marker + label there (the Break-Even
    Marker module) — never shown before the sweep reaches it, and never
    shown at all if breakeven_year is None (no faking a crossover that
    isn't real, per that module's prohibited-misuse rule).
    """
    x0, y0, x1, y1 = chart_rect
    max_year = years[-1]
    all_values = series_a + series_b
    max_value = max(max(all_values), 0.0)
    min_value = min(min(all_values), 0.0)
    value_range = max_value - min_value or 1.0

    def to_px(year: float, value: float) -> tuple[float, float]:
        x = x0 + (year / max_year) * (x1 - x0)
        t = (value - min_value) / value_range
        y = y1 - t * (y1 - y0)
        return (x, y)

    zero_left = to_px(0, 0)
    zero_right = to_px(max_year, 0)
    draw.line([zero_left, zero_right], fill=_COMPARISON_AXIS_COLOR, width=1)

    visible_year_limit = max_year * sweep_fraction

    def draw_series(series: list[float], color: tuple) -> None:
        points = [to_px(yv, val) for yv, val in zip(years, series) if yv <= visible_year_limit + 1e-9]
        if len(points) >= 2:
            draw.line(points, fill=color, width=5, joint="curve")
        elif len(points) == 1:
            px, py = points[0]
            draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=color)

    draw_series(series_a, color_a)
    draw_series(series_b, color_b)

    if breakeven_year is not None and visible_year_limit >= breakeven_year and breakeven_alpha > 0:
        # Interpolate the series' value at the exact breakeven_year for the
        # marker dot — breakeven_year always falls exactly on a recorded
        # year in this module's real callers (RentVsBuySeries records one
        # point per whole year and breakeven_year is always one of them),
        # so an exact match is expected, not approximated.
        idx = min(range(len(years)), key=lambda i: abs(years[i] - breakeven_year))
        marker_x, marker_y = to_px(years[idx], series_a[idx])
        fill = tuple(int(c * breakeven_alpha) for c in _COMPARISON_BREAKEVEN_COLOR)
        draw.line([(marker_x, y0), (marker_x, y1)], fill=fill, width=2)
        draw.ellipse([marker_x - 6, marker_y - 6, marker_x + 6, marker_y + 6], fill=fill)
        label = f"BREAK-EVEN: YEAR {breakeven_year:.0f}"
        label_bbox = draw.textbbox((0, 0), label, font=label_font)
        label_w = label_bbox[2] - label_bbox[0]
        label_x = min(max(x0, marker_x - label_w / 2), x1 - label_w)
        draw.text((label_x, y0 - label_font.size - 12), label, font=label_font, fill=fill)


def _render_decision_comparison_frame(
    width: int, height: int,
    option_a_label: str, option_a_final_value: float, option_b_label: str, option_b_final_value: float,
    panel_t: float, winner: Optional[str],
    years: list[float], series_a: list[float], series_b: list[float],
    sweep_fraction: float, breakeven_year: Optional[float], breakeven_alpha: float,
    prefix: str, suffix: str, decimals: int,
    label_font: ImageFont.FreeTypeFont, value_font: ImageFont.FreeTypeFont, chart_label_font: ImageFont.FreeTypeFont,
) -> Image.Image:
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)

    panel_a_value = option_a_final_value * panel_t
    panel_b_value = option_b_final_value * panel_t
    panel_bottom = _draw_comparison_panel(
        draw, width, int(height * 0.14),
        option_a_label, _format_value(panel_a_value, prefix, suffix, decimals),
        option_b_label, _format_value(panel_b_value, prefix, suffix, decimals),
        label_font, value_font, winner if panel_t >= 0.999 else None,
    )

    chart_top = panel_bottom + int(height * 0.06)
    chart_rect = (int(width * 0.10), chart_top, int(width * 0.90), chart_top + int(height * 0.32))
    _draw_cost_line_chart(
        draw, chart_rect, years, series_a, series_b, sweep_fraction,
        _COMPARISON_OTHER_COLOR, _COMPARISON_WINNER_COLOR,
        breakeven_year, breakeven_alpha, chart_label_font,
    )

    return img


def render_decision_comparison_clip(
    output_path: str,
    option_a_label: str, option_a_series: list[float],
    option_b_label: str, option_b_series: list[float],
    years: list[float],
    breakeven_year: Optional[float],
    prefix: str = "$", suffix: str = "", decimals: int = 0,
    duration: float = 8.0, fps: int = 24, width: int = 1080, height: int = 1920,
) -> str:
    """
    Renders a real MP4 for the Decision Comparison family's "proof" beat:
    a Comparison Panel (two final totals counting up side by side, winner
    in Telemetry Gold), then a Cumulative Cost Line sweeping across
    `years` for both series, then a Break-Even Marker at breakeven_year
    once the sweep reaches it — matching
    docs/v2/finance/FINANCE_PROOF_ARCHITECTURE.md's Decision Comparison
    scene grammar exactly. `option_a_series`/`option_b_series` must be
    real, pre-computed values (e.g. from evidence.rent_vs_buy_breakeven) —
    this function only draws them, it never computes or estimates a
    number itself, the same "never fabricate" contract
    counter_spec_for_topic() already follows.

    The winner is derived from the series' own final values (lower is
    better — this renders NET COST, not value), never asserted
    independently, so the panel and the chart can never disagree about
    who wins.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")
    if not years or len(years) != len(option_a_series) or len(years) != len(option_b_series):
        raise FinanceGraphicsError("years, option_a_series, and option_b_series must be equal-length and non-empty")

    winner = "a" if option_a_series[-1] <= option_b_series[-1] else "b"

    label_font = _get_font(int(height * 0.024))
    value_font = _get_font(int(height * 0.052))
    chart_label_font = _get_font(int(height * 0.022))

    n_frames = max(2, int(duration * fps))
    PANEL_FRACTION = 0.35
    BREAKEVEN_FADE_FRACTION = 0.08
    panel_frames = max(1, int(n_frames * PANEL_FRACTION))
    chart_frames = n_frames - panel_frames

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_comparison_") as tmp:
        for i in range(n_frames):
            if i < panel_frames:
                panel_t = _smoothstep(min(1.0, i / max(1, panel_frames - 1)))
                sweep_fraction = 0.0
                breakeven_alpha = 0.0
            else:
                panel_t = 1.0
                chart_i = i - panel_frames
                sweep_fraction = _smoothstep(min(1.0, chart_i / max(1, chart_frames - 1)))
                if breakeven_year is not None:
                    breakeven_sweep_year = sweep_fraction * years[-1]
                    frames_since_reached = max(0.0, (breakeven_sweep_year - breakeven_year) / years[-1] * chart_frames)
                    fade_frames = max(1, int(chart_frames * BREAKEVEN_FADE_FRACTION))
                    breakeven_alpha = min(1.0, frames_since_reached / fade_frames) if breakeven_sweep_year >= breakeven_year else 0.0
                else:
                    breakeven_alpha = 0.0

            frame = _render_decision_comparison_frame(
                width, height,
                option_a_label, option_a_series[-1], option_b_label, option_b_series[-1],
                panel_t, winner,
                years, option_a_series, option_b_series,
                sweep_fraction, breakeven_year, breakeven_alpha,
                prefix, suffix, decimals,
                label_font, value_font, chart_label_font,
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
                f"ffmpeg failed to encode decision comparison clip (exit {proc.returncode}): {proc.stderr[-500:]}"
            )

    return str(out)


# ---------------------------------------------------------------------------
# Calculation second scene grammar (NDCH Finance exemplar-promotion mission,
# docs/v2/finance_production/CALCULATION_SECOND_GRAMMAR.md): a single value
# over time, with an optional threshold/payoff marker, sweep-revealed left
# to right — the Cumulative Curve + Threshold/Payoff Marker grammar. Not a
# topic-specific renderer: takes plain data (values/time_labels/threshold_
# index), the same "no topic_id parameter" contract every other render_*
# function in this module already follows. Reuses the exact color language
# (_COMPARISON_WINNER_COLOR/_COMPARISON_OTHER_COLOR/_COMPARISON_AXIS_COLOR)
# and frame-sequence-then-ffmpeg-encode pattern render_decision_comparison_
# clip already established, rather than inventing a second visual system.
# ---------------------------------------------------------------------------

def _draw_single_series_chart(
    draw: ImageDraw.ImageDraw, chart_rect: tuple[int, int, int, int],
    time_labels: list[float], values: list[float], sweep_fraction: float,
    threshold_index: Optional[int], threshold_label: str,
    label_font: ImageFont.FreeTypeFont,
) -> None:
    """
    Draws one series as a sweep-revealed polyline within chart_rect — the
    portion before threshold_index in Bone White, the portion from
    threshold_index onward in Telemetry Gold (the milestone has been
    reached), matching the existing Finance color language (gold = payoff/
    positive milestone) rather than inventing a new rule. threshold_index
    is a real, meaningful index into the series the caller found before
    calling this function — never inferred here, never faked when None
    (the same "never fake a crossover that isn't real" discipline
    _draw_cost_line_chart already follows for breakeven_year=None).
    """
    x0, y0, x1, y1 = chart_rect
    max_t = time_labels[-1] if time_labels[-1] != 0 else 1.0
    max_value = max(max(values), 0.0)
    min_value = min(min(values), 0.0)
    value_range = max_value - min_value or 1.0

    def to_px(t: float, value: float) -> tuple[float, float]:
        x = x0 + (t / max_t) * (x1 - x0)
        frac = (value - min_value) / value_range
        y = y1 - frac * (y1 - y0)
        return (x, y)

    zero_left = to_px(0, 0)
    zero_right = to_px(max_t, 0)
    draw.line([zero_left, zero_right], fill=_COMPARISON_AXIS_COLOR, width=1)

    visible_t_limit = max_t * sweep_fraction
    visible_points = [
        (t, v) for t, v in zip(time_labels, values) if t <= visible_t_limit + 1e-9
    ]

    def _segment_color(idx: int) -> tuple:
        if threshold_index is not None and idx >= threshold_index:
            return _COMPARISON_WINNER_COLOR
        return _COMPARISON_OTHER_COLOR

    for i in range(len(visible_points) - 1):
        p0 = to_px(*visible_points[i])
        p1 = to_px(*visible_points[i + 1])
        draw.line([p0, p1], fill=_segment_color(i + 1), width=5, joint="curve")
    if len(visible_points) == 1:
        px, py = to_px(*visible_points[0])
        draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=_segment_color(0))

    if threshold_index is not None and threshold_index < len(time_labels):
        threshold_t = time_labels[threshold_index]
        if visible_t_limit >= threshold_t:
            marker_x, marker_y = to_px(threshold_t, values[threshold_index])
            draw.line([(marker_x, y0), (marker_x, y1)], fill=_COMPARISON_WINNER_COLOR, width=2)
            draw.ellipse([marker_x - 6, marker_y - 6, marker_x + 6, marker_y + 6], fill=_COMPARISON_WINNER_COLOR)
            label_bbox = draw.textbbox((0, 0), threshold_label, font=label_font)
            label_w = label_bbox[2] - label_bbox[0]
            label_x = min(max(x0, marker_x - label_w / 2), x1 - label_w)
            draw.text((label_x, y0 - label_font.size - 12), threshold_label, font=label_font, fill=_COMPARISON_WINNER_COLOR)


def _render_curve_threshold_frame(
    width: int, height: int, label: str, current_value: float,
    time_labels: list[float], values: list[float], sweep_fraction: float,
    threshold_index: Optional[int], threshold_label: str,
    prefix: str, suffix: str, decimals: int,
    label_font: ImageFont.FreeTypeFont, value_font: ImageFont.FreeTypeFont, chart_label_font: ImageFont.FreeTypeFont,
) -> Image.Image:
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)

    label_bbox = draw.textbbox((0, 0), label, font=label_font)
    draw.text(((width - (label_bbox[2] - label_bbox[0])) / 2, int(height * 0.06)), label, font=label_font, fill=_COMPARISON_OTHER_COLOR)

    value_text = _format_value(current_value, prefix, suffix, decimals)
    value_bbox = draw.textbbox((0, 0), value_text, font=value_font)
    draw.text(((width - (value_bbox[2] - value_bbox[0])) / 2, int(height * 0.10)), value_text, font=value_font, fill=_COMPARISON_WINNER_COLOR)

    chart_top = int(height * 0.22)
    chart_rect = (int(width * 0.10), chart_top, int(width * 0.90), chart_top + int(height * 0.32))
    _draw_single_series_chart(
        draw, chart_rect, time_labels, values, sweep_fraction,
        threshold_index, threshold_label, chart_label_font,
    )

    return img


def render_curve_threshold_clip(
    output_path: str,
    label: str, values: list[float], time_labels: list[float],
    threshold_index: Optional[int] = None, threshold_label: str = "",
    prefix: str = "$", suffix: str = "", decimals: int = 0,
    duration: float = 8.0, fps: int = 24, width: int = 1080, height: int = 1920,
) -> str:
    """
    Renders a real MP4: a single value-over-time series (`values`, aligned
    to `time_labels`) sweep-reveals left to right, with an optional
    threshold/payoff marker at `threshold_index` — the Calculation family's
    second scene grammar (docs/v2/finance_production/
    CALCULATION_SECOND_GRAMMAR.md), distinct from render_counter_clip's
    stacked-equation shell. `values` may be increasing (a savings target
    being approached) or decreasing (a debt balance being paid down) —
    the axis auto-scales around zero from the real data, never assumes
    non-negative, matching _draw_cost_line_chart's existing behavior.

    threshold_index=None (default) draws no marker at all — never fakes a
    milestone that isn't real, the same discipline render_decision_
    comparison_clip's breakeven_year=None already follows. Raises
    FinanceGraphicsError on empty/mismatched-length series or non-positive
    duration, matching every other renderer's no-silent-failure contract.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")
    if not values or not time_labels or len(values) != len(time_labels):
        raise FinanceGraphicsError("values and time_labels must be equal-length and non-empty")
    if threshold_index is not None and not (0 <= threshold_index < len(values)):
        raise FinanceGraphicsError(f"threshold_index {threshold_index!r} out of range for {len(values)} values")

    label_font = _get_font(int(height * 0.024))
    value_font = _get_font(int(height * 0.052))
    chart_label_font = _get_font(int(height * 0.022))

    n_frames = max(2, int(duration * fps))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_curve_") as tmp:
        for i in range(n_frames):
            sweep_fraction = _smoothstep(min(1.0, i / max(1, n_frames - 1)))
            visible_t_limit = time_labels[-1] * sweep_fraction
            visible_idxs = [idx for idx, t in enumerate(time_labels) if t <= visible_t_limit + 1e-9]
            current_value = values[visible_idxs[-1]] if visible_idxs else values[0]

            frame = _render_curve_threshold_frame(
                width, height, label, current_value,
                time_labels, values, sweep_fraction,
                threshold_index, threshold_label,
                prefix, suffix, decimals,
                label_font, value_font, chart_label_font,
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
                f"ffmpeg failed to encode curve/threshold clip (exit {proc.returncode}): {proc.stderr[-500:]}"
            )

    return str(out)


# ---------------------------------------------------------------------------
# Decision Comparison second scene grammar (NDCH Finance exemplar-promotion
# mission, docs/v2/finance_production/DECISION_COMPARISON_SECOND_GRAMMAR.md):
# a list of conditions, each with a winner (or "depends"), sweep-revealed
# top to bottom, ending on a free-text conclusion. Selected specifically
# because it natively supports "depends on" answers and avoids a
# simplistic green-vs-red bias — every winner renders in the same
# Telemetry Gold used everywhere else in the Finance identity, never a
# red/green pair, and a condition can resolve to "depends" with neutral
# (Bone White) formatting rather than being forced to pick a side.
# ---------------------------------------------------------------------------

_CONDITION_MAP_NEUTRAL_COLOR = (150, 155, 170)  # muted, distinct from both Bone White and Telemetry Gold — a "depends" row must not read as an accidental non-answer


def _render_condition_map_frame(
    width: int, height: int, option_a_label: str, option_b_label: str,
    conditions: list[dict], n_visible: int, conclusion: str, conclusion_alpha: float,
    header_font: ImageFont.FreeTypeFont, row_font: ImageFont.FreeTypeFont, conclusion_font: ImageFont.FreeTypeFont,
) -> Image.Image:
    img = Image.new("RGB", (width, height), (10, 12, 18))
    draw = ImageDraw.Draw(img)

    # Real defect found by inspecting an actual rendered frame
    # (dc_high_deductible_vs_low_deductible, NDCH Finance exemplar-
    # promotion mission): an unwrapped "HIGH DEDUCTIBLE  vs.  LOW
    # DEDUCTIBLE" header ran past both edges of the 1080px-wide frame.
    # Word-wraps via the same _draw_centered_wrapped helper every other
    # long label in this module already uses, rather than assuming every
    # option-label pair is short enough to fit on one line.
    header_text = f"{option_a_label}  vs.  {option_b_label}"
    _draw_centered_wrapped(draw, header_text, header_font, width, int(height * 0.06), fill=_COMPARISON_OTHER_COLOR)

    row_top = int(height * 0.16)
    row_height = int(height * 0.09)
    max_w = int(width * 0.86)
    for i in range(n_visible):
        cond = conditions[i]
        winner = cond.get("winner")
        if winner == "a":
            color = _COMPARISON_WINNER_COLOR
            winner_text = f"-> {option_a_label}"
        elif winner == "b":
            color = _COMPARISON_WINNER_COLOR
            winner_text = f"-> {option_b_label}"
        else:
            color = _CONDITION_MAP_NEUTRAL_COLOR
            winner_text = "-> DEPENDS"

        y = row_top + i * row_height
        lines = _wrap_text_to_width(draw, cond["condition"], row_font, max_w)
        for li, line in enumerate(lines):
            draw.text((int(width * 0.07), y + li * (row_font.size + 4)), line, font=row_font, fill=_COMPARISON_OTHER_COLOR)
        winner_y = y + len(lines) * (row_font.size + 4)
        draw.text((int(width * 0.07), winner_y), winner_text, font=row_font, fill=color)

    if conclusion and conclusion_alpha > 0:
        box_top = row_top + len(conditions) * row_height + int(height * 0.02)
        box_bottom = box_top + int(height * 0.12)
        fill_alpha_color = tuple(int(c * conclusion_alpha) for c in _COMPARISON_WINNER_COLOR)
        draw.rectangle([int(width * 0.06), box_top, int(width * 0.94), box_bottom], outline=fill_alpha_color, width=2)
        lines = _wrap_text_to_width(draw, conclusion, conclusion_font, int(width * 0.80))
        text_y = box_top + int(height * 0.02)
        for line in lines:
            line_bbox = draw.textbbox((0, 0), line, font=conclusion_font)
            draw.text(((width - (line_bbox[2] - line_bbox[0])) / 2, text_y), line, font=conclusion_font, fill=fill_alpha_color)
            text_y += conclusion_font.size + 6

    return img


def render_condition_map_clip(
    output_path: str,
    option_a_label: str, option_b_label: str, conditions: list[dict], conclusion: str = "",
    duration: float = 8.0, fps: int = 24, width: int = 1080, height: int = 1920,
) -> str:
    """
    Renders a real MP4: a list of conditions sweep-reveals top to bottom,
    each showing which option wins under that specific condition (or
    "DEPENDS" if genuinely conditional) — Decision Comparison's second
    scene grammar. `conditions` is `[{"condition": str, "winner": "a"|"b"|
    "depends"}, ...]`, plain data — no topic_id parameter, matching every
    other renderer in this module. If `conclusion` is empty, no synthesis
    box is drawn at all — never fabricates a "depends on" summary that
    wasn't actually supplied, the same discipline every other optional-
    marker in this module already follows (threshold_index=None,
    breakeven_year=None).

    Deliberately never uses a literal red/green pair for winner/loser —
    every winner renders in the same Telemetry Gold used everywhere else
    in the Finance visual identity, and a "depends" condition gets a
    distinct neutral color rather than being forced onto either side.
    """
    if duration <= 0:
        raise FinanceGraphicsError(f"duration must be positive, got {duration!r}")
    if not conditions:
        raise FinanceGraphicsError("conditions must be a non-empty list")
    for c in conditions:
        if "condition" not in c or "winner" not in c:
            raise FinanceGraphicsError(f"each condition needs 'condition' and 'winner' keys, got {c!r}")
        if c["winner"] not in ("a", "b", "depends"):
            raise FinanceGraphicsError(f"winner must be 'a', 'b', or 'depends', got {c['winner']!r}")

    header_font = _get_font(int(height * 0.028))
    row_font = _get_font(int(height * 0.024))
    conclusion_font = _get_font(int(height * 0.022))

    n_frames = max(2, int(duration * fps))
    n_conditions = len(conditions)
    REVEAL_FRACTION = 0.7  # conditions reveal across the first 70% of the clip, conclusion holds for the rest
    reveal_frames = max(1, int(n_frames * REVEAL_FRACTION))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="finance_graphics_condition_map_") as tmp:
        for i in range(n_frames):
            reveal_t = min(1.0, i / max(1, reveal_frames - 1))
            n_visible = min(n_conditions, int(reveal_t * n_conditions) + (1 if reveal_t > 0 else 0))
            conclusion_alpha = 0.0
            if i >= reveal_frames:
                conclusion_t = (i - reveal_frames) / max(1, n_frames - reveal_frames - 1)
                conclusion_alpha = _smoothstep(min(1.0, conclusion_t))

            frame = _render_condition_map_frame(
                width, height, option_a_label, option_b_label,
                conditions, n_visible, conclusion, conclusion_alpha,
                header_font, row_font, conclusion_font,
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
                f"ffmpeg failed to encode condition map clip (exit {proc.returncode}): {proc.stderr[-500:]}"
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


def curve_threshold_spec_for_topic(topic_id: str) -> Optional[dict]:
    """
    Returns the real (label, values, time_labels, threshold) spec for
    render_curve_threshold_clip() — Calculation's second scene grammar
    (docs/v2/finance_production/CALCULATION_SECOND_GRAMMAR.md). Checked
    BEFORE counter_spec_for_topic() in live_generation.py's dispatch, so
    a topic assigned to this grammar never falls through to the original
    equation shell. Same "never fabricate" contract as every other
    *_spec_for_topic() function — None for any topic this function
    doesn't have a real template for, never a guessed value.
    """
    from v2.evidence import compound_growth, remaining_loan_balance

    if topic_id == "calc_mortgage_amortization":
        years = list(range(0, 31, 3))
        values = [remaining_loan_balance(350000, 0.065, 30, y) for y in years]
        return {
            "label": "MORTGAGE BALANCE", "values": values, "time_labels": years,
            "threshold_index": len(values) - 1, "threshold_label": "PAID OFF",
            "prefix": "$", "suffix": "", "decimals": 0, "time_unit": "YEARS",
        }
    if topic_id == "calc_emergency_fund_runway":
        fund_start, monthly_expense = 18000, 3600
        months = list(range(0, 6))
        values = [max(0.0, fund_start - monthly_expense * m) for m in months]
        return {
            "label": "FUND BALANCE", "values": values, "time_labels": months,
            "threshold_index": len(values) - 1, "threshold_label": "RUNWAY ENDS",
            "prefix": "$", "suffix": "", "decimals": 0, "time_unit": "MONTHS",
        }
    if topic_id == "calc_debt_payoff_timeline":
        months = list(range(0, 37, 3))
        values = [remaining_loan_balance(8000, 0.22, 3, m / 12) for m in months]
        return {
            "label": "CARD BALANCE", "values": values, "time_labels": months,
            "threshold_index": len(values) - 1, "threshold_label": "PAID OFF",
            "prefix": "$", "suffix": "", "decimals": 0, "time_unit": "MONTHS",
        }
    # Finance production batch 002 (2026-08-30): both topics below reuse
    # this exact grammar and this exact evidence.py function — only the
    # topic-specific numbers are new, same "never fabricate" contract as
    # every entry above.
    if topic_id == "calc_car_loan_total_cost":
        years = list(range(0, 7))
        values = [remaining_loan_balance(35000, 0.07, 6, y) for y in years]
        return {
            "label": "LOAN BALANCE", "values": values, "time_labels": years,
            "threshold_index": len(values) - 1, "threshold_label": "PAID OFF",
            "prefix": "$", "suffix": "", "decimals": 0, "time_unit": "YEARS",
        }
    if topic_id == "calc_retirement_savings_timeline":
        from v2.evidence import time_to_reach_target

        sample_years = [0, 2, 4, 6, 8, 10]
        values = [compound_growth(500, 0.07, y) for y in sample_years]
        # Real crossing point (not a rounded/guessed year) — the closed-form
        # compound_growth() value at the exact year time_to_reach_target()
        # (a separate, monthly-simulated function) computes for this same
        # target, so the final sampled point is the actual $100k crossing,
        # not an interpolated guess. The two methods differ by ~$70 on a
        # $100k base (closed-form vs. monthly simulation) — expected
        # rounding between two independently real computations, not a
        # fabricated number.
        years_to_target = time_to_reach_target(500, 0.07, 100000)
        sample_years.append(round(years_to_target))
        values.append(compound_growth(500, 0.07, years_to_target))
        return {
            "label": "SAVINGS BALANCE", "values": values, "time_labels": sample_years,
            "threshold_index": len(values) - 1, "threshold_label": "$100K REACHED",
            "prefix": "$", "suffix": "", "decimals": 0, "time_unit": "YEARS",
        }
    return None


def hook_reveal_spec_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Returns the ordered reveal stages for render_hook_reveal_clip(), or
    None for topics without a real spec — same "never fabricate" contract
    as counter_spec_for_topic(). Reuses counter_spec_for_topic()'s own
    numbers rather than recomputing them, so the hook and proof scenes can
    never disagree about the final value.
    """
    spec = counter_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "compound_100mo_20yr":
        monthly = spec["contributions_end_value"] / (20 * 12)
        return [
            {"text": f"${monthly:,.0f}/MONTH"},
            {"text": "20 YEARS"},
            {"text": _format_value(spec["end_value"], spec["prefix"], spec["suffix"], spec["decimals"])},
        ]
    return None


_CURVE_HOOK_STAGES: dict[str, list[dict]] = {
    "calc_mortgage_amortization": [{"text": "$350,000 MORTGAGE"}, {"text": "WHAT'S LEFT OVER 30 YEARS"}],
    "calc_emergency_fund_runway": [{"text": "$18,000 SAVED"}, {"text": "$3,600/MONTH ESSENTIALS"}],
    "calc_debt_payoff_timeline": [{"text": "$8,000 CARD BALANCE"}, {"text": "22% APR"}],
}


def curve_hook_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Hook-beat reveal stages for Calculation's second scene grammar
    (curve_threshold_spec_for_topic) — checked before hook_reveal_spec_
    for_topic() in live_generation.py's hook dispatch chain, same pattern
    as curve_payoff_stages_for_topic. The hook text itself (the initial
    contrast/fact-setup) doesn't derive mechanically from the curve's
    numeric series the way payoff's "started/ended" framing does, so
    this is a direct per-topic map rather than a computed derivation —
    still gated behind curve_threshold_spec_for_topic() returning non-
    None first, so it can never apply to a topic outside this grammar.
    """
    if curve_threshold_spec_for_topic(topic_id) is None:
        return None
    return _CURVE_HOOK_STAGES.get(topic_id)


def payoff_reveal_spec_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Returns the ordered escalating reveal stages for the payoff beat via
    render_hook_reveal_clip() — same "never fabricate" contract as
    counter_spec_for_topic(), and reuses its own numbers so payoff can
    never disagree with proof about the final value.

    Editorial direction (review of the 2026-07-15 validation render, item
    4): the payoff must escalate to its own conclusion, not repeat
    proof's balance-first layout. Order is contributed -> growth ->
    final balance, so the balance — already taught in proof — is what
    the viewer is left holding at the very end, not what they see first:
    "I put in less than half of what I ended up with."

    Wording matches proof's equation labels exactly (2026-07-16 final
    lock pass) — "YOU CONTRIBUTED" / "COMPOUNDING ADDED" — so the reel
    never uses two different phrasings for the same relationship.
    """
    spec = counter_spec_for_topic(topic_id)
    if spec is None:
        return None
    contributions_end_value = spec.get("contributions_end_value")
    if contributions_end_value is None:
        return None

    def fmt(v: float) -> str:
        return _format_value(v, spec["prefix"], spec["suffix"], spec["decimals"])

    growth_value = spec["end_value"] - contributions_end_value
    return [
        {"text": f"YOU CONTRIBUTED {fmt(contributions_end_value)}"},
        {"text": f"COMPOUNDING ADDED {fmt(growth_value)}"},
        {"text": f"FINAL BALANCE {fmt(spec['end_value'])}"},
    ]


def curve_payoff_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Payoff-beat escalating reveal stages for Calculation's second scene
    grammar (curve_threshold_spec_for_topic) — same escalating-reveal
    mechanism as the original grammar's payoff (render_hook_reveal_clip),
    but derived from the curve's own start/end/threshold values instead
    of a contributions/growth split, since a declining-balance or
    depletion curve has no "growth" component to report. Checked before
    payoff_reveal_spec_for_topic() in live_generation.py's payoff
    dispatch chain — the latter would return None for these topics anyway
    (no contributions_end_value), but this is explicit rather than
    incidental, matching every other grammar's dispatch pattern.
    """
    spec = curve_threshold_spec_for_topic(topic_id)
    if spec is None:
        return None

    def fmt(v: float) -> str:
        return _format_value(v, spec["prefix"], spec["suffix"], spec["decimals"])

    start_value = spec["values"][0]
    span = spec["time_labels"][-1] - spec["time_labels"][0]
    # Real GitHub Actions dispatch manual review (2026-07-25, PR #9) found
    # the generic "PERIODS" label ("30 PERIODS LATER") was vague and
    # unclear for a viewer, even though the math was correct - fixed by
    # requiring every curve_threshold_spec_for_topic() entry to name its
    # own real unit (never a guessed/default one).
    time_unit = spec["time_unit"]
    return [
        {"text": f"STARTED AT {fmt(start_value)}"},
        {"text": f"{span:.0f} {time_unit} LATER"},
        {"text": spec.get("threshold_label") or "REACHED THE END"},
    ]


# ---------------------------------------------------------------------------
# Decision Comparison topic specs (Phase 6 pilot) — same "never fabricate"
# contract as the Calculation specs above: every number here traces back
# to evidence.rent_vs_buy_breakeven's real simulation, never a hand-picked
# placeholder.
# ---------------------------------------------------------------------------

def comparison_spec_for_topic(topic_id: str) -> Optional[dict]:
    """
    Returns the real (series, labels, breakeven) spec for
    render_decision_comparison_clip(), or None for topics without a real
    spec. All rate/price assumptions are stated explicitly in
    "assumptions" for on-screen/caption disclosure — the same "assumed 7%"
    discipline the locked Calculation template already follows.
    """
    from v2.evidence import rent_vs_buy_breakeven

    if topic_id == "dc_rent_vs_buy_breakeven":
        series = rent_vs_buy_breakeven(
            monthly_rent=1900, home_price=350000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.035,
            rent_growth_rate=0.035, renter_investment_return_rate=0.06, max_years=30,
        )
        return {
            "option_a_label": "RENTING", "option_a_series": series.rent_cumulative_cost,
            "option_b_label": "BUYING", "option_b_series": series.buy_net_cost,
            "years": series.years, "breakeven_year": series.breakeven_year,
            "prefix": "$", "suffix": "", "decimals": 0,
            "assumptions": (
                "Assumes $1,900/month rent (3.5% annual growth), a $350,000 home "
                "with 20% down, a 6.5% 30-year mortgage rate, 2% annual property "
                "tax/insurance/maintenance, 3.5% annual home appreciation, and "
                "that a renter invests what they save at a 6% annual return."
            ),
        }
    return None


def comparison_hook_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Hook-beat reveal stages for render_hook_reveal_clip() — Decision
    Comparison's equivalent of hook_reveal_spec_for_topic(), reusing
    comparison_spec_for_topic()'s own numbers so hook and proof can never
    disagree about the breakeven year.
    """
    spec = comparison_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "dc_rent_vs_buy_breakeven":
        breakeven = spec["breakeven_year"]
        payoff_text = f"BREAK-EVEN: YEAR {breakeven:.0f}" if breakeven is not None else "BUYING NEVER BREAKS EVEN"
        return [
            {"text": "RENT $1,900/MONTH"},
            {"text": "OR BUY A $350,000 HOME"},
            {"text": payoff_text},
        ]
    return None


def comparison_payoff_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Payoff-beat escalating reveal stages via render_hook_reveal_clip() —
    Decision Comparison's equivalent of payoff_reveal_spec_for_topic().
    Order is rent's final net cost -> buy's final net cost -> the
    breakeven conclusion, so the actionable takeaway (WHEN buying wins) is
    what the viewer is left holding at the very end.
    """
    spec = comparison_spec_for_topic(topic_id)
    if spec is None:
        return None

    def fmt(v: float) -> str:
        return _format_value(v, spec["prefix"], spec["suffix"], spec["decimals"])

    if topic_id == "dc_rent_vs_buy_breakeven":
        rent_final = spec["option_a_series"][-1]
        buy_final = spec["option_b_series"][-1]
        breakeven = spec["breakeven_year"]
        conclusion = f"BUYING WINS AFTER YEAR {breakeven:.0f}" if breakeven is not None else "RENTING WINS THE WHOLE WAY"
        return [
            {"text": f"30-YEAR RENT COST {fmt(rent_final)}"},
            {"text": f"30-YEAR BUY NET COST {fmt(buy_final)}"},
            {"text": conclusion},
        ]
    return None


# ---------------------------------------------------------------------------
# Decision Comparison second scene grammar (NDCH Finance exemplar-promotion
# mission, docs/v2/finance_production/DECISION_COMPARISON_SECOND_GRAMMAR.md):
# render_condition_map_clip()'s topic dispatch. Checked BEFORE
# comparison_spec_for_topic() in live_generation.py so a topic assigned to
# this grammar never falls through to the cumulative-cost-line shell.
# Every condition/winner/conclusion below is an editorial judgment about a
# real, structural tradeoff (never a fabricated number) — the mission's own
# evidence standard for this grammar: qualitative claims, clearly labeled
# as conditional, not computed values pretending to be facts.
# ---------------------------------------------------------------------------

_CONDITION_MAP_SPECS: dict[str, dict] = {
    "dc_15yr_vs_30yr_mortgage": {
        "option_a_label": "15-YEAR", "option_b_label": "30-YEAR",
        "conditions": [
            {"condition": "IF YOU CAN AFFORD THE HIGHER PAYMENT", "winner": "a"},
            {"condition": "IF YOU NEED MORE MONTHLY CASH FLEXIBILITY", "winner": "b"},
            {"condition": "IF YOU PLAN TO MOVE WITHIN A FEW YEARS", "winner": "depends"},
        ],
        "conclusion": "THE 15-YEAR SAVES MORE INTEREST; THE 30-YEAR KEEPS MORE CASH AVAILABLE EACH MONTH",
    },
    "dc_avalanche_vs_snowball": {
        "option_a_label": "AVALANCHE", "option_b_label": "SNOWBALL",
        "conditions": [
            {"condition": "IF YOU WANT THE MATHEMATICALLY OPTIMAL PATH", "winner": "a"},
            {"condition": "IF YOU NEED EARLY WINS TO STAY MOTIVATED", "winner": "b"},
            {"condition": "IF YOUR BALANCES ARE SIMILAR SIZES", "winner": "depends"},
        ],
        "conclusion": "AVALANCHE SAVES MORE INTEREST; SNOWBALL IS A BEHAVIORAL STRATEGY, NOT A MATH ONE",
    },
    "dc_high_deductible_vs_low_deductible": {
        "option_a_label": "HIGH DEDUCTIBLE", "option_b_label": "LOW DEDUCTIBLE",
        "conditions": [
            {"condition": "IF YOU RARELY FILE CLAIMS", "winner": "a"},
            {"condition": "IF YOU EXPECT A LARGE CLAIM", "winner": "b"},
            {"condition": "IF YOU CAN'T ABSORB A LARGE OUT-OF-POCKET COST", "winner": "b"},
        ],
        "conclusion": "THE RIGHT DEDUCTIBLE DEPENDS ON YOUR RISK TOLERANCE AND SAVINGS, NOT A GUARANTEED OUTCOME",
    },
    # Finance production batch 002 (2026-08-30): both entries below follow
    # the exact same editorial contract as the three above — a real,
    # defensible structural tradeoff, clearly conditional, never a
    # fabricated number pretending to be a fact.
    "dc_fixed_vs_variable_rate": {
        "option_a_label": "FIXED RATE", "option_b_label": "VARIABLE RATE",
        "conditions": [
            {"condition": "IF YOU WANT PREDICTABLE PAYMENTS", "winner": "a"},
            {"condition": "IF RATES ARE EXPECTED TO FALL", "winner": "b"},
            {"condition": "IF YOU CAN'T ABSORB A PAYMENT INCREASE", "winner": "a"},
        ],
        "conclusion": "FIXED TRADES A HIGHER STARTING RATE FOR CERTAINTY; VARIABLE TRADES CERTAINTY FOR A LOWER STARTING RATE",
    },
    "dc_lease_vs_buy_car": {
        "option_a_label": "LEASING", "option_b_label": "BUYING",
        "conditions": [
            {"condition": "IF YOU WANT A NEW CAR EVERY FEW YEARS", "winner": "a"},
            {"condition": "IF YOU DRIVE HIGH ANNUAL MILEAGE", "winner": "b"},
            {"condition": "IF YOU WANT TO BUILD EQUITY IN THE VEHICLE", "winner": "b"},
        ],
        "conclusion": "LEASING LOWERS MONTHLY COST WITH NO EQUITY BUILT; BUYING COSTS MORE UPFRONT BUT BUILDS OWNERSHIP",
    },
}


def condition_map_spec_for_topic(topic_id: str) -> Optional[dict]:
    """Returns the real (option labels, conditions, conclusion) spec for
    render_condition_map_clip(), or None for topics without a real
    template — same 'never fabricate' contract as every other
    *_spec_for_topic() function."""
    return _CONDITION_MAP_SPECS.get(topic_id)


def condition_map_hook_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """Hook-beat reveal stages for the condition-map grammar — checked
    before comparison_hook_stages_for_topic() in live_generation.py's
    hook dispatch chain. Gated behind condition_map_spec_for_topic()
    returning non-None, so it can never apply outside this grammar."""
    spec = condition_map_spec_for_topic(topic_id)
    if spec is None:
        return None
    return [
        {"text": f"{spec['option_a_label']} OR {spec['option_b_label']}"},
        {"text": "THE ANSWER DEPENDS ON YOUR SITUATION"},
    ]


def condition_map_payoff_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """Payoff-beat escalating reveal stages for the condition-map grammar
    — the conclusion itself, escalating from the two options to the
    synthesized 'depends on' takeaway, so it's the last thing the viewer
    sees, matching every other grammar's payoff-beat convention."""
    spec = condition_map_spec_for_topic(topic_id)
    if spec is None:
        return None
    return [
        {"text": spec["option_a_label"]},
        {"text": spec["option_b_label"]},
        {"text": spec["conclusion"]},
    ]


# ---------------------------------------------------------------------------
# System Explanation family (NDCH Proof Engine V1 mission) — the Flow
# Diagram module. Deliberately reuses render_hook_reveal_clip() unchanged
# for all three beats (hook/proof/payoff) rather than building a new
# renderer: a linear N-stage chain with a connector between stages and a
# final-stage emphasis IS exactly what render_hook_reveal_clip already
# does. The only new work is the per-topic stage content, matching
# UNIVERSAL_VISUAL_MODULES.md's "Flow Diagram reuses the Comparison
# module's layout pattern" note — in practice it reuses the hook-reveal
# renderer instead, which turned out to be the closer fit once the
# family's visual grammar was scoped to a linear chain.
# ---------------------------------------------------------------------------

def flow_diagram_spec_for_topic(topic_id: str) -> Optional[dict]:
    """
    Returns the real computed economics behind a System Explanation
    topic's flow chain, or None for topics without a real spec — same
    "never fabricate" contract as counter_spec_for_topic()/
    comparison_spec_for_topic().
    """
    from v2.evidence import bank_lending_spread_example

    if topic_id == "se_how_banks_make_money":
        example = bank_lending_spread_example(
            deposit_amount=10_000, reserve_ratio=0.10, deposit_rate=0.005, loan_rate=0.06,
        )
        return {
            "deposit_amount": example.deposit_amount, "amount_lent": example.amount_lent,
            "interest_paid_to_depositor": example.interest_paid_to_depositor,
            "interest_earned_on_loan": example.interest_earned_on_loan,
            "bank_revenue": example.bank_revenue, "spread_pct": example.spread_pct,
            "stage_count": 4,
            "assumptions": (
                "Illustrative example: $10,000 in deposits/funding, a 10% reserve ratio, a 0.5% "
                "rate paid to depositors, and a 6% rate charged to borrowers. Deposits are one "
                "funding source among several. Actual rates and funding structures vary by bank "
                "and account type."
            ),
        }
    if topic_id == "se_credit_card_payment_flow":
        # NDCH Finance exemplar-promotion mission: a mechanism/sequence
        # topic with no illustrative arithmetic (unlike banking's rate-
        # spread example) — no computed_results in the design-time
        # evidence brief this promotes (docs/v2/transformer_validation/
        # se_credit_card_payment_flow/topic_contract.yaml), so this spec
        # exists only to gate "this topic has a real template," not to
        # carry numbers. stage_count matches the 4-stage mechanism chain.
        return {"stage_count": 4, "assumptions": (
            "General card-network mechanics: merchant -> acquiring bank -> card network -> "
            "issuing bank, with an approval/decline response. Authorization is near-instant; "
            "settlement (funds reaching the merchant) typically takes 1-3 business days. "
            "Interchange fee is paid by the merchant, not the cardholder, and its exact rate "
            "varies by card network, merchant category, and processor agreement."
        )}
    if topic_id == "se_index_fund_tracking":
        # Same rationale as se_credit_card_payment_flow — a compositional-
        # replication mechanism with no illustrative arithmetic payoff.
        return {"stage_count": 3, "assumptions": (
            "General index-fund mechanics: an index provider defines constituent companies "
            "and weights; the fund buys the same companies at the same relative weights and "
            "rebalances when the index's own list changes. Small tracking error versus the "
            "index is normal and expected, driven by fund fees and rebalancing timing lag — "
            "not a sign of mismanagement. Past tracking performance does not guarantee future "
            "results."
        )}
    # Finance production batch 002 (2026-08-30): three new System
    # Explanation topics, same "mechanism chain, not illustrative
    # arithmetic" contract as the two above. se_how_credit_scores_work's
    # percentages are FICO's own publicly disclosed general weighting
    # (real, cited industry figures, not invented); se_how_inflation_
    # erodes_value's payoff uses the Rule of 72 (a standard, real
    # financial heuristic) on a clearly-labeled illustrative rate.
    if topic_id == "se_how_credit_scores_work":
        return {"stage_count": 4, "assumptions": (
            "FICO's own published general weighting: payment history about 35%, amounts owed "
            "about 30%, length of credit history about 15%, credit mix about 10%, new credit "
            "about 10%. Exact scoring models vary by bureau and version; these are FICO's own "
            "disclosed general weights, not a guaranteed formula for any individual score."
        )}
    if topic_id == "se_how_insurance_pools_risk":
        return {"stage_count": 4, "assumptions": (
            "General insurance-pooling mechanics: a large group pays premiums into a shared "
            "pool; the insurer uses actuarial data to estimate expected claims; most "
            "policyholders in a given period file no claim; payouts to the few who do are "
            "funded by the pool built from everyone's premiums. Individual premiums reflect "
            "assessed risk and vary by insurer, policy type, and jurisdiction."
        )}
    if topic_id == "se_how_inflation_erodes_value":
        return {"stage_count": 3, "assumptions": (
            "Illustrative example using a 3% average annual inflation rate (a commonly cited "
            "historical U.S. average, not a forecast) and the Rule of 72 (72 / rate ≈ years to "
            "halve purchasing power). Actual inflation varies year to year and by country; this "
            "is an illustrative rate, not a guaranteed or current figure."
        )}
    return None


def flow_diagram_hook_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """Hook-beat reveal stages via render_hook_reveal_clip() — the rate
    contrast itself (what a bank pays depositors vs. what it charges
    borrowers), reusing flow_diagram_spec_for_topic()'s own numbers so
    hook and proof can never disagree.

    NDCH Proof Engine bank-interest pilot CORRECTION mission
    (2026-07-20): the prior hook ("YOU DEPOSIT $10,000" -> "BANK LENDS
    $9,000" -> "BANK KEEPS $490") led with a literal one-deposit-to-one-
    loan narrative before the viewer had any framing for it. The rate
    contrast is both the more defensible fact (a bank paying X% while
    charging Y% is directly true, no funding-mechanism claim required)
    and the sharper hook — it appears in the first stage, matching "the
    rate contrast should appear within the first 1 to 2 seconds."
    """
    spec = flow_diagram_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "se_how_banks_make_money":
        return [
            {"text": "0.5% PAID TO DEPOSITORS"},
            {"text": "6% CHARGED ON LOANS"},
        ]
    if topic_id == "se_credit_card_payment_flow":
        return [{"text": "PAYMENT FEELS INSTANT"}, {"text": "FIVE PARTIES ARE INVOLVED"}]
    if topic_id == "se_index_fund_tracking":
        return [{"text": "THE FUND DOESN'T PREDICT"}, {"text": "IT COPIES"}]
    if topic_id == "se_how_credit_scores_work":
        return [{"text": "ONE NUMBER"}, {"text": "FIVE FACTORS DECIDE IT"}]
    if topic_id == "se_how_insurance_pools_risk":
        return [{"text": "YOU PAY EVEN WITHOUT A CLAIM"}, {"text": "THAT'S THE ENTIRE MECHANISM"}]
    if topic_id == "se_how_inflation_erodes_value":
        return [{"text": "SAME DOLLAR"}, {"text": "LESS IT BUYS EVERY YEAR"}]
    return None


def flow_diagram_proof_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Proof-beat reveal stages via render_hook_reveal_clip() — the funding
    and lending MECHANISM (not the arithmetic result, which belongs to
    the payoff beat). stage_count here must always equal
    flow_diagram_spec_for_topic()'s own "stage_count" field — enforced by
    quality_gate.py's flow_chain_stage_count_matches_canonical_source.

    NDCH Proof Engine bank-interest pilot CORRECTION mission
    (2026-07-20): replaces "$10,000 DEPOSITED -> BANK LENDS $9,000 ->
    CHARGES 6%, PAYS 0.5% -> BANK KEEPS $490" (a literal one-deposit-to-
    one-loan chain) with the corrected mechanism — deposits are one
    funding source feeding a pooled, constrained system, not a direct
    transfer. "UNDER RISK + REGULATORY LIMITS" is the one phrase doing
    the real conceptual work: it signals a constrained system rather than
    a 1:1 mapping, without turning the Short into a banking-regulation
    lecture.
    """
    spec = flow_diagram_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "se_how_banks_make_money":
        return [
            {"text": "DEPOSITS + OTHER FUNDING"},
            {"text": "BANK FUNDING POOL"},
            {"text": "LOANS, UNDER RISK + REGULATORY LIMITS"},
            {"text": "PAYS 0.5% / CHARGES 6%"},
        ]
    if topic_id == "se_credit_card_payment_flow":
        return [
            {"text": "MERCHANT -> ACQUIRING BANK"},
            {"text": "ACQUIRING BANK -> CARD NETWORK"},
            {"text": "CARD NETWORK -> ISSUING BANK"},
            {"text": "APPROVAL OR DECLINE SENT BACK"},
        ]
    if topic_id == "se_index_fund_tracking":
        return [
            {"text": "INDEX PROVIDER SETS THE LIST"},
            {"text": "FUND BUYS THE SAME COMPANIES"},
            {"text": "WEIGHTED BY COMPANY SIZE"},
        ]
    if topic_id == "se_how_credit_scores_work":
        return [
            {"text": "YOU BORROW + REPAY"},
            {"text": "LENDERS REPORT TO BUREAUS"},
            {"text": "A MODEL WEIGHS THE FACTORS"},
            {"text": "A SCORE IS OUTPUT"},
        ]
    if topic_id == "se_how_insurance_pools_risk":
        return [
            {"text": "MANY POLICYHOLDERS PAY PREMIUMS"},
            {"text": "PREMIUMS FORM A SHARED POOL"},
            {"text": "ACTUARIES ESTIMATE EXPECTED CLAIMS"},
            {"text": "PAYOUTS DRAWN FROM THE POOL"},
        ]
    if topic_id == "se_how_inflation_erodes_value":
        return [
            {"text": "PRICES RISE OVER TIME"},
            {"text": "WAGES + SAVINGS DON'T ALWAYS KEEP PACE"},
            {"text": "THE SAME DOLLAR BUYS LESS"},
        ]
    return None


def flow_diagram_payoff_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """Payoff-beat escalating reveal stages via render_hook_reveal_clip()
    — the illustrative arithmetic and its correctly-labeled result, as
    the last graphic the viewer sees.

    NDCH Proof Engine bank-interest pilot CORRECTION mission
    (2026-07-20): replaces "YOU EARNED $50 IN INTEREST -> THE BANK EARNED
    $540 ON YOUR MONEY -> THE BANK KEEPS THE $490 DIFFERENCE" (labels the
    result as something the bank keeps, reading as final profit) with the
    required "GROSS INTEREST SPREAD" label — the mission's canonical
    example arithmetic, unchanged, only the final label corrected. The
    required "not pure profit" qualification and "illustrative example"
    framing live in narration/captions (see live_generation.py's
    FINANCE_EVIDENCE_GROUNDING_GUIDANCE and the canonical evidence
    contract's required_qualifiers) rather than as on-screen subtext —
    render_hook_reveal_clip() has no per-stage subtext concept, and
    adding one would be a renderer change this correction mission is
    explicitly scoped to avoid.
    """
    spec = flow_diagram_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "se_how_banks_make_money":
        return [
            {"text": f"{_format_value(spec['deposit_amount'], '$', '', 0)} × 0.5% = "
                     f"{_format_value(spec['interest_paid_to_depositor'], '$', '', 0)} PAID"},
            {"text": f"{_format_value(spec['amount_lent'], '$', '', 0)} × 6% = "
                     f"{_format_value(spec['interest_earned_on_loan'], '$', '', 0)} RECEIVED"},
            {"text": f"GROSS INTEREST SPREAD ABOUT {_format_value(spec['bank_revenue'], '$', '', 0)}"},
        ]
    if topic_id == "se_credit_card_payment_flow":
        return [
            {"text": "AUTHORIZATION IN SECONDS"},
            {"text": "SETTLEMENT IN 1-3 BUSINESS DAYS"},
            {"text": "INTERCHANGE FEE ABOUT 1-3%"},
        ]
    if topic_id == "se_index_fund_tracking":
        return [
            {"text": "INDEX CHANGES ITS LIST"},
            {"text": "FUND REBALANCES TO MATCH"},
            {"text": "TRACKING IS ONGOING, NOT ONE-TIME"},
        ]
    if topic_id == "se_how_credit_scores_work":
        return [
            {"text": "PAYMENT HISTORY ABOUT 35%"},
            {"text": "AMOUNTS OWED ABOUT 30%"},
            {"text": "THE REST: HISTORY LENGTH, MIX, NEW CREDIT"},
        ]
    if topic_id == "se_how_insurance_pools_risk":
        return [
            {"text": "MOST POLICYHOLDERS FILE NO CLAIM"},
            {"text": "THE FEW WHO DO ARE COVERED BY THE POOL"},
            {"text": "RISK IS SHARED, NOT ELIMINATED"},
        ]
    if topic_id == "se_how_inflation_erodes_value":
        return [
            {"text": "AT 3% INFLATION"},
            {"text": "PURCHASING POWER HALVES IN ABOUT 24 YEARS"},
            {"text": "RULE OF 72: 72 / RATE = YEARS"},
        ]
    return None


def flow_diagram_explanation_stages_for_topic(topic_id: str) -> Optional[list[dict]]:
    """
    Explanation-beat reveal stages via render_hook_reveal_clip() — the
    cost/loss qualification content (the payoff's gross interest spread is
    NOT final profit).

    NDCH Proof Engine System Explanation final defect correction mission
    (2026-07-21): the explanation beat previously relied on stock footage
    for this content, which surfaced a real, confirmed defect (a flat-lay
    of notebooks with visible handwritten text — "WORK WORK WORK,"
    "Sleep!!! Eat Relax SPA Sleep" — that both the query pool and the
    non-OCR text-presence heuristic failed to prevent). Rather than try to
    perfectly filter arbitrary third-party footage, this eliminates the
    risk at its root for this specific beat/topic: a designed graphic,
    reusing render_hook_reveal_clip() unchanged (same "reuse before
    build" discipline as every other beat in this family), needs no
    external footage at all. The final stage is deliberately a WORD
    ("NET PROFIT (LOWER)"), never a fabricated number — this pilot's
    evidence contract has no canonical source for an actual net-profit
    figure, and computing one here would violate the same "never
    fabricate a number without a source" rule the rest of this module
    already follows.
    """
    spec = flow_diagram_spec_for_topic(topic_id)
    if spec is None:
        return None

    if topic_id == "se_how_banks_make_money":
        return [
            {"text": f"GROSS SPREAD ABOUT {_format_value(spec['bank_revenue'], '$', '', 0)}"},
            {"text": "MINUS OPERATING COSTS"},
            {"text": "MINUS LOAN LOSSES"},
            {"text": "NET PROFIT (LOWER)"},
        ]
    if topic_id == "se_credit_card_payment_flow":
        return [
            {"text": "FEE PAID BY THE MERCHANT"},
            {"text": "SPLIT AMONG BANKS + NETWORK"},
            {"text": "EXACT RATE VARIES BY CARD + PROCESSOR"},
        ]
    if topic_id == "se_index_fund_tracking":
        return [
            {"text": "SMALL TRACKING ERROR IS NORMAL"},
            {"text": "FEES + TIMING CAUSE THE GAP"},
            {"text": "PAST TRACKING DOES NOT GUARANTEE FUTURE RESULTS"},
        ]
    if topic_id == "se_how_credit_scores_work":
        return [
            {"text": "MODELS VARY BY BUREAU + VERSION"},
            {"text": "NO SINGLE ACTION GUARANTEES A SCORE CHANGE"},
            {"text": "CONSISTENT, ON-TIME BEHAVIOR MATTERS MOST"},
        ]
    if topic_id == "se_how_insurance_pools_risk":
        return [
            {"text": "PREMIUMS REFLECT ASSESSED RISK"},
            {"text": "PRICING VARIES BY INSURER + POLICY"},
            {"text": "A LOW-CLAIM YEAR ISN'T A GUARANTEE OF LOWER FUTURE RATES"},
        ]
    if topic_id == "se_how_inflation_erodes_value":
        return [
            {"text": "3% IS AN ILLUSTRATIVE AVERAGE, NOT A FORECAST"},
            {"text": "ACTUAL INFLATION VARIES YEAR TO YEAR"},
            {"text": "CASH LOSES VALUE FASTER WHEN INFLATION IS HIGHER"},
        ]
    return None
