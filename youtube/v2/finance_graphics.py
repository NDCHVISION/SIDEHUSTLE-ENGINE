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
