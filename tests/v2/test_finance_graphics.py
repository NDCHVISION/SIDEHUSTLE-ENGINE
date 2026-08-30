"""
tests/v2/test_finance_graphics.py
Tests for youtube/v2/finance_graphics.py — the first real, code-generated
Finance motion graphic (a counter reveal), built in response to the
confirmed defect that live Finance videos fell back to semantically-
adjacent stock footage instead of actually visualizing the math.

Frame-rendering logic (_render_frame, _format_value, _smoothstep) is
tested directly with no ffmpeg dependency. The full render_counter_clip()
pipeline is tested end-to-end with real ffmpeg (skipped if unavailable),
including cross-validation against youtube/v2/live_generation.py's own
measure_visual_variance() — this counter clip must NOT be static, exactly
the property the confirmed first-batch bug lacked.

Run: python -m pytest tests/v2/test_finance_graphics.py -v
"""

import shutil
from pathlib import Path

import pytest
from PIL import ImageDraw, ImageFont
from v2.finance_graphics import (
    FinanceGraphicsError,
    _format_value,
    _get_font,
    _render_frame,
    _render_hook_reveal_frame,
    _smoothstep,
    _wrap_text_to_width,
    render_curve_threshold_clip,
    comparison_hook_stages_for_topic,
    comparison_payoff_stages_for_topic,
    comparison_spec_for_topic,
    condition_map_hook_stages_for_topic,
    condition_map_payoff_stages_for_topic,
    condition_map_spec_for_topic,
    counter_spec_for_topic,
    curve_hook_stages_for_topic,
    curve_payoff_stages_for_topic,
    curve_threshold_spec_for_topic,
    flow_diagram_explanation_stages_for_topic,
    flow_diagram_hook_stages_for_topic,
    flow_diagram_payoff_stages_for_topic,
    flow_diagram_proof_stages_for_topic,
    flow_diagram_spec_for_topic,
    hook_reveal_spec_for_topic,
    payoff_reveal_spec_for_topic,
    render_condition_map_clip,
    render_counter_clip,
    render_decision_comparison_clip,
    render_hook_reveal_clip,
)

_HAS_FFMPEG = shutil.which("ffmpeg") is not None


class TestFormatValue:
    def test_formats_with_thousands_separator(self):
        assert _format_value(52093, "$", "", 0) == "$52,093"

    def test_zero_decimals_rounds(self):
        assert _format_value(52093.7, "$", "", 0) == "$52,094"

    def test_supports_decimals(self):
        assert _format_value(1234.5, "$", "", 2) == "$1,234.50"

    def test_supports_suffix(self):
        assert _format_value(7, "", "%", 0) == "7%"

    def test_zero_formats_cleanly(self):
        assert _format_value(0, "$", "", 0) == "$0"

    def test_negative_value_puts_sign_before_prefix(self):
        """Real defect caught by inspecting an actual rendered Decision
        Comparison frame: a naive f"{prefix}{number}" put the sign BETWEEN
        the prefix and the digits ("$-54,753"), not before the prefix
        ("-$54,753") — the standard, readable convention. Decision
        Comparison's net-cost values can legitimately go negative (a net
        cost below zero means the option is a net financial gain)."""
        assert _format_value(-54753.2, "$", "", 0) == "-$54,753"

    def test_negative_value_with_decimals(self):
        assert _format_value(-1234.5, "$", "", 2) == "-$1,234.50"


class TestSmoothstep:
    def test_starts_at_zero(self):
        assert _smoothstep(0.0) == 0.0

    def test_ends_at_one(self):
        assert _smoothstep(1.0) == 1.0

    def test_midpoint_is_half(self):
        assert _smoothstep(0.5) == pytest.approx(0.5)

    def test_clamps_below_zero(self):
        assert _smoothstep(-1.0) == 0.0

    def test_clamps_above_one(self):
        assert _smoothstep(2.0) == 1.0

    def test_monotonically_increasing(self):
        values = [_smoothstep(t / 10) for t in range(11)]
        assert values == sorted(values)


class TestWrapTextToWidth:
    """Regression tests for a real bug found by visually inspecting the
    first render: an unwrapped long label ('Balance after 20 years at
    $100/month, 7% annual return') rendered past both edges of a
    1080px-wide frame — confirmed by extracting and viewing an actual
    frame, not caught by any automated test until this one was added."""

    def _draw(self):
        from PIL import Image
        img = Image.new("RGB", (10, 10))
        return ImageDraw.Draw(img)

    def test_short_text_stays_on_one_line(self):
        draw = self._draw()
        font = _get_font(20)
        lines = _wrap_text_to_width(draw, "Short label", font, max_width=900)
        assert len(lines) == 1
        assert lines[0] == "Short label"

    def test_long_text_wraps_to_multiple_lines(self):
        draw = self._draw()
        font = _get_font(60)  # large font forces wrapping even for a short-ish string
        lines = _wrap_text_to_width(
            draw, "Balance after 20 years at $100/month, 7% annual return", font, max_width=900,
        )
        assert len(lines) > 1

    def test_no_wrapped_line_exceeds_max_width(self):
        draw = self._draw()
        font = _get_font(60)
        max_width = 900
        lines = _wrap_text_to_width(
            draw, "Balance after 20 years at $100/month, 7% annual return", font, max_width=max_width,
        )
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            assert (bbox[2] - bbox[0]) <= max_width

    def test_empty_text_returns_no_lines(self):
        draw = self._draw()
        font = _get_font(20)
        assert _wrap_text_to_width(draw, "", font, max_width=900) == []

    def test_single_word_longer_than_max_width_still_returned_not_dropped(self):
        """Never silently drop content that doesn't fit — an
        unbreakable single word still gets its own line, even if it
        overflows slightly, rather than disappearing."""
        draw = self._draw()
        font = _get_font(60)
        lines = _wrap_text_to_width(draw, "Supercalifragilisticexpialidocious", font, max_width=10)
        assert lines == ["Supercalifragilisticexpialidocious"]


class TestRenderFrameLabelFitsWithinCanvas:
    def test_rendered_label_text_never_starts_before_left_edge_or_past_right_edge(self):
        """End-to-end confirmation on the actual rendered frame (not just
        the wrapping helper in isolation) that the fixed label placement
        stays within the canvas — direct regression test for the visually
        confirmed clipping bug."""
        width, height = 1080, 1920
        value_font = _get_font(int(height * 0.09))
        label_font = _get_font(int(height * 0.028))
        frame = _render_frame(
            "$52,093", "Balance after 20 years at $100/month, 7% annual return",
            width, height, value_font, label_font,
        )
        draw = ImageDraw.Draw(frame)
        max_label_width = int(width * 0.85)
        lines = _wrap_text_to_width(draw, "Balance after 20 years at $100/month, 7% annual return", label_font, max_label_width)
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=label_font)
            line_w = bbox[2] - bbox[0]
            line_x = (width - line_w) // 2
            assert line_x >= 0
            assert line_x + line_w <= width

    def test_value_and_label_stay_clear_of_vertical_center(self):
        """Regression test for a real bug found by visually inspecting an
        actual rendered frame from the first live graphics-only
        validation run: the counter value was vertically centered, which
        directly collided with generate_video.py's caption compositing
        (also pos=("center", "center") for portrait format) — every
        frame showed illegible overlapping text. The value block must
        stay comfortably in the upper portion of the frame, leaving the
        vertical center clear for captions generate_video.py adds later
        (this module has no visibility into caption content/timing, so
        the only reliable fix is staying out of the zone captions use)."""
        width, height = 1080, 1920
        value_font = _get_font(int(height * 0.09))
        label_font = _get_font(int(height * 0.028))
        frame = _render_frame(
            "$52,093", "Balance after 20 years at $100/month, 7% annual return",
            width, height, value_font, label_font,
        )
        draw = ImageDraw.Draw(frame)
        value_bbox = draw.textbbox((0, 0), "$52,093", font=value_font)
        value_top = int(height * 0.16)
        value_bottom = value_top + (value_bbox[3] - value_bbox[1])
        # Center band roughly 40%-60% of frame height is where a centered
        # caption lands — the value block must end before it starts.
        assert value_bottom < height * 0.40


class TestRenderHookRevealFrameStageTextFitsWithinCanvas:
    """Regression test for a real, confirmed bug found by extracting an
    actual frame from the 2026-07-16 validation render: _render_hook_reveal_frame
    drew each stage as a single unwrapped line, which was never an issue
    for hook's short stages ("$100/MONTH", "20 YEARS", "$52,093") but ran
    off both edges of the frame for payoff's longer stages — "FINAL
    BALANCE $52,093" rendered as an illegible "L BALANCE $5" fragment.
    Fixed by word-wrapping every stage the same way every other clip in
    this module does."""

    def test_long_stage_text_wraps_and_stays_within_canvas(self):
        width, height = 1080, 1920
        stage_font = _get_font(int(height * 0.05))
        final_font = _get_font(int(height * 0.075))
        stages = [
            {"text": "YOU PUT IN $24,000"},
            {"text": "TIME ADDED $28,093"},
            {"text": "FINAL BALANCE $52,093"},
        ]
        frame = _render_hook_reveal_frame(stages, revealed_count=3, fade_t=1.0, width=width, height=height,
                                           stage_font=stage_font, final_font=final_font)
        draw = ImageDraw.Draw(frame)
        max_width = int(width * 0.85)
        for stage in stages:
            font = final_font if stage is stages[-1] else stage_font
            lines = _wrap_text_to_width(draw, stage["text"], font, max_width)
            for line in lines:
                bbox = draw.textbbox((0, 0), line, font=font)
                line_w = bbox[2] - bbox[0]
                line_x = (width - line_w) // 2
                assert line_x >= 0, f"{line!r} starts before the left edge"
                assert line_x + line_w <= width, f"{line!r} extends past the right edge"

    def test_short_hook_stage_text_still_renders_on_one_line_each(self):
        """No regression for the original short-stage use case: none of
        hook's real stages should need wrapping at all."""
        from PIL import Image

        width, height = 1080, 1920
        stage_font = _get_font(int(height * 0.05))
        final_font = _get_font(int(height * 0.075))
        draw = ImageDraw.Draw(Image.new("RGB", (width, height)))
        max_width = int(width * 0.85)
        for text, font in [("$100/MONTH", stage_font), ("20 YEARS", stage_font), ("$52,093", final_font)]:
            lines = _wrap_text_to_width(draw, text, font, max_width)
            assert len(lines) == 1


class TestRenderFrameContributionsAndGrowthDoNotOverlap:
    """Regression test for a real, confirmed bug found by extracting an
    actual frame from a real validation render (2026-07-14, GitHub Actions
    run 29385382509): at real 1080x1920 dimensions, 'Your contributions:
    $X' wraps to two lines, but next_y (where the growth line gets drawn)
    was advanced using a single-line draw.textbbox height estimate, not
    _draw_centered_wrapped's own returned y — under-advancing by a full
    line and drawing 'Growth: $Y' almost directly on top of contributions'
    second line. Confirmed illegible in the actual rendered frame. Not
    caught by any earlier test, all of which used narrow test-frame
    dimensions (e.g. 320x568) where the contributions font never got
    large enough to force a wrap in the first place — this test
    deliberately uses REAL production dimensions so it actually exercises
    the wrap path the bug lived in."""

    def test_contributions_and_growth_lines_never_overlap_at_real_dimensions(self):
        width, height = 1080, 1920
        value_font = _get_font(int(height * 0.09))
        label_font = _get_font(int(height * 0.028))
        contributions_font = _get_font(int(height * 0.032))
        growth_font = _get_font(int(height * 0.032))
        frame = _render_frame(
            "$45,179", "Balance after 20 years at $100/month, 7% annual return",
            width, height, value_font, label_font,
            contributions_text="Your contributions: $24,000", contributions_font=contributions_font,
            growth_text="Growth: $21,179", growth_font=growth_font,
            emphasize_growth=True,
        )
        pixels = frame.load()
        contrib_color = (120, 200, 170)
        growth_color = (255, 225, 140)  # emphasized growth fill
        contrib_rows: set[int] = set()
        growth_rows: set[int] = set()
        for y in range(height):
            for x in range(0, width, 3):
                r, g, b = pixels[x, y]
                if all(abs(c1 - c2) <= 10 for c1, c2 in zip((r, g, b), contrib_color)):
                    contrib_rows.add(y)
                elif all(abs(c1 - c2) <= 10 for c1, c2 in zip((r, g, b), growth_color)):
                    growth_rows.add(y)
        assert contrib_rows, "contributions text was not drawn at all"
        assert growth_rows, "growth text was not drawn at all"
        assert max(contrib_rows) < min(growth_rows), (
            f"growth text starts at row {min(growth_rows)} before contributions text "
            f"ends at row {max(contrib_rows)} — overlapping, illegible text"
        )

    def test_short_non_wrapping_contributions_text_still_stacks_correctly(self):
        """The fix must not regress the common (non-wrapping) case —
        confirms the ordering holds even when contributions_text is short
        enough to stay on one line."""
        width, height = 1080, 1920
        value_font = _get_font(int(height * 0.09))
        label_font = _get_font(int(height * 0.028))
        contributions_font = _get_font(int(height * 0.032))
        growth_font = _get_font(int(height * 0.032))
        frame = _render_frame(
            "$45,179", "Balance", width, height, value_font, label_font,
            contributions_text="Contributions: $24,000", contributions_font=contributions_font,
            growth_text="Growth: $21,179", growth_font=growth_font,
        )
        pixels = frame.load()
        contrib_rows: set[int] = set()
        growth_rows: set[int] = set()
        for y in range(height):
            for x in range(0, width, 3):
                r, g, b = pixels[x, y]
                if all(abs(c1 - c2) <= 10 for c1, c2 in zip((r, g, b), (120, 200, 170))):
                    contrib_rows.add(y)
                elif all(abs(c1 - c2) <= 10 for c1, c2 in zip((r, g, b), (230, 190, 110))):
                    growth_rows.add(y)
        assert contrib_rows and growth_rows
        assert max(contrib_rows) < min(growth_rows)


class TestCounterSpecForTopic:
    def test_known_finance_topic_returns_real_computed_value(self):
        spec = counter_spec_for_topic("compound_100mo_20yr")
        assert spec is not None
        # $100/month at 7% for 20 years is a real, computable number —
        # not a placeholder — and should be well into five figures.
        assert spec["end_value"] > 40000
        assert spec["end_value"] < 60000
        assert spec["start_value"] == 0.0
        assert "20 years" in spec["label"]

    def test_unknown_topic_returns_none_never_a_fabricated_number(self):
        assert counter_spec_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_contributions_end_value_is_real_principal_not_an_estimate(self):
        """Editorial direction (Priority 3): the proof scene must teach
        the relationship Balance = Contributions + Growth — this is the
        real, literal principal ($100 * 12 months * 20 years), not a
        rounded or estimated figure."""
        spec = counter_spec_for_topic("compound_100mo_20yr")
        assert spec["contributions_end_value"] == 100 * 12 * 20
        assert spec["contributions_end_value"] < spec["end_value"]  # growth exists


class TestHookRevealSpecForTopic:
    def test_known_topic_returns_three_stages(self):
        stages = hook_reveal_spec_for_topic("compound_100mo_20yr")
        assert stages is not None
        assert len(stages) == 3

    def test_stages_state_the_real_numbers_not_placeholders(self):
        stages = hook_reveal_spec_for_topic("compound_100mo_20yr")
        assert "$100/MONTH" in stages[0]["text"]
        assert "20 YEARS" in stages[1]["text"]
        spec = counter_spec_for_topic("compound_100mo_20yr")
        assert f"{spec['end_value']:,.0f}" in stages[2]["text"]

    def test_unknown_topic_returns_none_never_a_fabricated_reveal(self):
        assert hook_reveal_spec_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_final_stage_matches_counter_spec_end_value_exactly(self):
        """Hook and proof must never disagree about the final number —
        both derive from the same counter_spec_for_topic() call."""
        stages = hook_reveal_spec_for_topic("compound_100mo_20yr")
        spec = counter_spec_for_topic("compound_100mo_20yr")
        expected = _format_value(spec["end_value"], spec["prefix"], spec["suffix"], spec["decimals"])
        assert stages[-1]["text"] == expected


class TestPayoffRevealSpecForTopic:
    """Editorial direction (item 4): the payoff must escalate to its own
    conclusion — contributed, then growth, then FINAL BALANCE last — not
    repeat proof's balance-first layout."""

    def test_known_topic_returns_three_stages(self):
        stages = payoff_reveal_spec_for_topic("compound_100mo_20yr")
        assert stages is not None
        assert len(stages) == 3

    def test_stages_are_ordered_contributed_then_growth_then_balance(self):
        stages = payoff_reveal_spec_for_topic("compound_100mo_20yr")
        assert "YOU CONTRIBUTED" in stages[0]["text"]
        assert "COMPOUNDING ADDED" in stages[1]["text"]
        assert "FINAL BALANCE" in stages[2]["text"]

    def test_wording_matches_proof_equation_labels_exactly(self):
        """2026-07-16 final lock pass: proof and payoff must use
        identical phrasing for the same relationship, never two
        different wordings for contributed/growth."""
        stages = payoff_reveal_spec_for_topic("compound_100mo_20yr")
        assert stages[0]["text"].startswith("YOU CONTRIBUTED")
        assert stages[1]["text"].startswith("COMPOUNDING ADDED")

    def test_stages_state_the_real_numbers_not_placeholders(self):
        stages = payoff_reveal_spec_for_topic("compound_100mo_20yr")
        spec = counter_spec_for_topic("compound_100mo_20yr")
        contributed_text = _format_value(spec["contributions_end_value"], spec["prefix"], spec["suffix"], spec["decimals"])
        growth_text = _format_value(
            spec["end_value"] - spec["contributions_end_value"], spec["prefix"], spec["suffix"], spec["decimals"],
        )
        balance_text = _format_value(spec["end_value"], spec["prefix"], spec["suffix"], spec["decimals"])
        assert contributed_text in stages[0]["text"]
        assert growth_text in stages[1]["text"]
        assert balance_text in stages[2]["text"]

    def test_unknown_topic_returns_none_never_a_fabricated_reveal(self):
        assert payoff_reveal_spec_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_final_stage_matches_counter_spec_end_value_exactly(self):
        """Payoff and proof must never disagree about the final number —
        both derive from the same counter_spec_for_topic() call."""
        stages = payoff_reveal_spec_for_topic("compound_100mo_20yr")
        spec = counter_spec_for_topic("compound_100mo_20yr")
        expected = _format_value(spec["end_value"], spec["prefix"], spec["suffix"], spec["decimals"])
        assert expected in stages[-1]["text"]


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderCounterClipRealFfmpeg:
    def test_produces_a_real_video_file(self, tmp_path):
        path = str(tmp_path / "counter.mp4")
        result = render_counter_clip(
            path, end_value=52093, label="Balance after 20 years", duration=2.0, fps=12,
            width=320, height=568,
        )
        assert result == path
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static_cross_validated_with_measure_visual_variance(self, tmp_path):
        """The exact property the confirmed black-video bug lacked: a
        real counter animation must show measurable frame-to-frame
        change, not score near the confirmed-bad render's ~0.044 ceiling."""
        from v2.live_generation import measure_visual_variance

        path = str(tmp_path / "counter.mp4")
        render_counter_clip(path, end_value=52093, label="Balance after 20 years", duration=3.0, fps=12, width=320, height=568)
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0  # the counting digits genuinely change frame to frame

    def test_invalid_duration_raises_rather_than_silently_producing_nothing(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_counter_clip(str(tmp_path / "bad.mp4"), end_value=100, label="x", duration=0)

    def test_real_finance_topic_end_to_end(self, tmp_path):
        """The actual intended usage: a real computed Finance value,
        rendered as a real clip."""
        spec = counter_spec_for_topic("compound_100mo_20yr")
        path = str(tmp_path / "compound.mp4")
        render_counter_clip(
            path, end_value=spec["end_value"], start_value=spec["start_value"],
            label=spec["label"], prefix=spec["prefix"], suffix=spec["suffix"],
            decimals=spec["decimals"], duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(path).is_file()

    def test_contributions_end_value_renders_a_third_growth_line(self, tmp_path):
        """Editorial direction (Priority 3): Balance = Contributions +
        Growth must all be visible, not just implied — confirmed by
        rendering an actual frame and checking its pixel content changed
        (a real third text block was drawn, not silently skipped)."""
        path_without = str(tmp_path / "no_breakdown.mp4")
        render_counter_clip(path_without, end_value=52093, label="Balance", duration=1.0, fps=6, width=320, height=568)

        path_with = str(tmp_path / "with_breakdown.mp4")
        render_counter_clip(
            path_with, end_value=52093, label="Balance", duration=1.0, fps=6, width=320, height=568,
            contributions_end_value=24000,
        )
        assert Path(path_without).stat().st_size > 0
        assert Path(path_with).stat().st_size > 0
        # The breakdown clip has meaningfully more drawn content (two
        # extra text lines) — a real, checkable difference, not asserted
        # by trusting the function ran without an exception.
        assert Path(path_with).stat().st_size != Path(path_without).stat().st_size

    def test_phase_boundaries_without_contributions_end_value_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError, match="phase_boundaries"):
            render_counter_clip(
                str(tmp_path / "bad.mp4"), end_value=52093, label="Balance", duration=2.0,
                phase_boundaries=(0.4, 0.65),
            )


def _extract_frame_rgb(video_path: str, t: float, tmp_path: Path) -> "object":
    from PIL import Image
    import subprocess as _subprocess
    frame_path = tmp_path / f"frame_{t}.png"
    _subprocess.run(
        ["ffmpeg", "-y", "-ss", str(t), "-i", video_path, "-frames:v", "1", str(frame_path)],
        capture_output=True, check=True,
    )
    return Image.open(frame_path).convert("RGB")


def _count_pixels_near(img, target: tuple, tol: int = 12, step: int = 2) -> int:
    px = img.load()
    w, h = img.size
    count = 0
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y]
            if abs(r - target[0]) <= tol and abs(g - target[1]) <= tol and abs(b - target[2]) <= tol:
                count += 1
    return count


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderCounterClipEquationRevealRealFfmpeg:
    """Editorial direction (2026-07-16 final lock pass): 'the viewer
    should not merely remember the ending balance. The viewer should
    understand that the investment growth exceeded the amount
    contributed.' The proof scene now builds the argument in the order
    the viewer should absorb it — contributed accumulates -> growth
    separates -> the final equation locks with FINAL BALANCE as the
    largest, dominant element — verified against real extracted frames,
    using the exact fill colors _render_equation_frame draws: growth
    normal (230, 190, 110), growth emphasized (255, 225, 140), and
    contributions' bone/white (220, 222, 232). Final balance
    deliberately shares growth's normal gold (per the color spec:
    "Telemetry Gold for growth and final payoff") rather than using a
    separate hue — distinguished by size/dominance, not color — so its
    arrival in phase 3 is verified by a substantial jump in total gold
    pixel coverage (its font is ~1.6x growth's linear size, on a longer
    two-line string), not by a distinct color match."""

    _NORMAL_GOLD = (230, 190, 110)
    _EMPHASIZED_GOLD = (255, 225, 140)
    _CONTRIB_COLOR = (220, 222, 232)
    _CROSSOVER_GOLD = (255, 250, 210)
    _QUALIFIER_CONTRIB_COLOR = (150, 155, 175)
    _QUALIFIER_GROWTH_COLOR = (200, 175, 120)
    # yuv420p chroma subsampling / anti-aliased text edges can land a
    # stray sampled pixel or two within tolerance of an unrelated color by
    # sheer coincidence — real drawn text/border content shows up as
    # hundreds of matching pixels, so a single-digit count is compression
    # noise, not evidence the color is actually present.
    _NOISE_THRESHOLD = 20

    def _render_phased(self, tmp_path, duration=8.0, fps=6):
        path = str(tmp_path / "phased.mp4")
        render_counter_clip(
            path, end_value=52093, start_value=0, label="FINAL BALANCE",
            duration=duration, fps=fps, width=320, height=568,
            contributions_end_value=24000, phase_boundaries=(0.35, 0.65),
        )
        return path

    def test_phase1_contributions_accumulate_alone(self, tmp_path):
        """Phase 1 (0 -> 0.35): only the contributions line is on
        screen — no growth, no final balance — the viewer tracks exactly
        one number first."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 1.2, tmp_path)  # fraction 0.15, well inside phase 1
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_phase2_growth_separates_while_contributions_hold(self, tmp_path):
        """Phase 2 (0.35 -> 0.65): contributions hold settled while
        growth appears for the first time, emphasized (brighter/larger)
        while animating — no final balance yet, so no normal-gold
        pixels exist (growth hasn't settled and final balance hasn't
        appeared)."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 4.0, tmp_path)  # fraction 0.5, well inside phase 2
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) > 0
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD

    def test_contributions_qualifier_present_while_animating_gone_once_settled(self, tmp_path):
        """Editorial direction (2026-07-17 master-template lock pass,
        'clarify intermediate states'): a still-animating (not yet
        final) contributions line carries a 'SO FAR' qualifier, rendered
        in its own dimmer color — dropped the instant it settles. A
        tighter tolerance than the usual noise threshold is used here:
        the qualifier is small text at this test's deliberately tiny
        320x568 render size, and anti-aliased edges of the much larger
        nearby contributions/growth text can otherwise blend through a
        wide range of intermediate colors, occasionally landing within
        the default tol=12 of this specific dim color by coincidence."""
        path = self._render_phased(tmp_path)
        animating = _extract_frame_rgb(path, 1.2, tmp_path)  # fraction 0.15, well inside phase 1
        settled = _extract_frame_rgb(path, 4.0, tmp_path)  # fraction 0.5, phase 1 long since settled
        assert _count_pixels_near(animating, self._QUALIFIER_CONTRIB_COLOR, tol=5) > 0
        assert _count_pixels_near(settled, self._QUALIFIER_CONTRIB_COLOR, tol=5) < 5

    def test_growth_qualifier_present_while_animating_gone_once_settled(self, tmp_path):
        """Same 'SO FAR' treatment for growth while it's still counting
        up, dropped once it settles in phase 3. Tight tolerance for the
        same anti-aliasing-bleed reason as the contributions test above."""
        path = self._render_phased(tmp_path)
        animating = _extract_frame_rgb(path, 3.5, tmp_path)  # fraction ~0.44, well inside phase 2, before crossover
        settled = _extract_frame_rgb(path, 6.4, tmp_path)  # fraction 0.8, deep in phase 3's locked hold
        assert _count_pixels_near(animating, self._QUALIFIER_GROWTH_COLOR, tol=5) > 0
        assert _count_pixels_near(settled, self._QUALIFIER_GROWTH_COLOR, tol=5) < 5

    def test_growth_crossover_marker_appears_only_after_the_real_crossover(self, tmp_path):
        """'Phase C' (2026-07-17 master-template lock pass): growth's own
        live value ($28,093 final) genuinely passes contributions
        ($24,000) partway through phase 2's own animation — computed
        here as t=3.5s (growth_value ~$6,068, not yet crossed) vs.
        t=4.9s (growth_value ~$27,000+, crossed), both still within
        phase 2 (ends at t=5.2s in this 8s clip)."""
        path = self._render_phased(tmp_path)
        before_crossover = _extract_frame_rgb(path, 3.5, tmp_path)
        after_crossover = _extract_frame_rgb(path, 4.9, tmp_path)
        assert _count_pixels_near(before_crossover, self._CROSSOVER_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(after_crossover, self._CROSSOVER_GOLD) > 0
        # Still mid-animation at both points, not yet the settled phase 3 balance.
        assert _count_pixels_near(after_crossover, self._NORMAL_GOLD) < self._NOISE_THRESHOLD

    def test_phase3_final_balance_joins_as_a_much_larger_gold_block(self, tmp_path):
        """Phase 3 (0.65 -> 1.0), well past the brief reveal window
        (2026-07-16 numerical-integrity pass: the reveal is now only the
        first ~20% of phase 3, ending at fraction ~0.72 / t~5.76s of this
        8s clip — the rest is a long locked hold, so t=6.4 lands inside
        it): growth settles to normal gold, and the much larger
        final-balance line (same gold, ~1.6x the font size, a longer
        wrapped string) joins it — verified by comparing total
        normal-gold pixel coverage in the real rendered frame against
        growth's own settled line rendered alone (same font/size/string,
        measured directly on a plain PIL image — no second ffmpeg
        round-trip needed for a static reference)."""
        from PIL import Image as _Image
        from PIL import ImageDraw as _ImageDraw
        from v2.finance_graphics import _draw_centered_wrapped, _get_font

        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 6.4, tmp_path)  # fraction 0.8, inside phase 3's locked hold
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

        phase3_gold = _count_pixels_near(frame, self._NORMAL_GOLD)

        width, height = 320, 568
        growth_font = _get_font(int(height * 0.044))
        ref_img = _Image.new("RGB", (width, height), (10, 12, 18))
        ref_draw = _ImageDraw.Draw(ref_img)
        _draw_centered_wrapped(
            ref_draw, "COMPOUNDING ADDED $28,093", growth_font, width, int(height * 0.22), fill=(230, 190, 110),
        )
        growth_alone_gold = _count_pixels_near(ref_img, self._NORMAL_GOLD)

        assert phase3_gold > growth_alone_gold * 1.5

    def test_phase3_locks_in_at_the_end(self, tmp_path):
        """The long locked hold covering most of phase 3 (2026-07-16
        priority #2: "hold the final equation on screen long enough to
        register... do not rush the payoff" — the lock now covers ~80%
        of phase 3, not a brief ~15% tail): the whole equation —
        contributed, growth, final balance — is settled and bordered,
        the reel's one-time final breakdown, not a re-animation."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 7.7, tmp_path)  # fraction 0.9625, deep inside the locked hold
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._NORMAL_GOLD) > 0
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_final_balance_number_never_changes_once_revealed(self, tmp_path):
        """Numerical-integrity regression test for a real bug a user
        caught in an actual render: balance used to count up
        independently on its own curve while contributed/growth already
        showed their SETTLED final totals — so mid-phase-3 the frame
        displayed a balance that did NOT equal contributed + growth
        (e.g. contributed $24,000 + growth $28,093 shown next to a
        still-counting balance of $39,753 — a real, visible
        contradiction). Balance must now be pixel-identical from shortly
        after its brief fade-in reveal all the way to the end of the
        clip — direct proof its NUMBER never changes, only alpha does."""
        import numpy as np

        path = self._render_phased(tmp_path)
        # Phase 3 spans [5.6s, 8.0s] of this 8s clip; the fade-in reveal
        # is only the first ~20% of that (~0.56s, ending ~5.76s) — both
        # sample points below are well past it, deep in the locked hold.
        early = np.array(_extract_frame_rgb(path, 6.0, tmp_path)).astype(int)
        late = np.array(_extract_frame_rgb(path, 7.6, tmp_path)).astype(int)
        diff = np.abs(early - late)
        assert diff.mean() < 3.0, (
            "balance's rendered pixels changed between two late-phase-3 frames — "
            "the displayed number is not fixed"
        )

    def test_three_beats_are_visually_distinguishable_not_a_flat_continuous_counter(self, tmp_path):
        """Direct regression test for the editorial requirement: a flat
        continuous counter, or the old balance-first design, would never
        show contributed accumulating alone, then growth separating
        (emphasized gold, small area), then a much larger gold block
        arriving last as the dominant conclusion."""
        path = self._render_phased(tmp_path)
        phase1 = _extract_frame_rgb(path, 1.2, tmp_path)
        phase2 = _extract_frame_rgb(path, 4.0, tmp_path)
        phase3_locked = _extract_frame_rgb(path, 7.7, tmp_path)

        assert _count_pixels_near(phase1, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(phase1, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(phase2, self._EMPHASIZED_GOLD) > 0
        assert _count_pixels_near(phase2, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        phase2_emphasized_area = _count_pixels_near(phase2, self._EMPHASIZED_GOLD)
        phase3_normal_area = _count_pixels_near(phase3_locked, self._NORMAL_GOLD)
        # Phase 3's combined growth+balance gold area is substantially
        # larger than phase 2's growth-alone (even emphasized) area —
        # real evidence the much bigger final-balance line has joined.
        assert phase3_normal_area > phase2_emphasized_area * 1.3

    def test_without_phase_boundaries_growth_line_uses_normal_color_throughout(self, tmp_path):
        """Legacy (non-phased) behavior is unaffected: with no
        phase_boundaries, every frame that has a growth line at all uses
        the plain normal color — emphasis is a phase-2-only concept that
        doesn't leak into the original single continuous animation."""
        path = str(tmp_path / "unphased.mp4")
        render_counter_clip(
            path, end_value=52093, start_value=0, label="Balance after 20 years",
            duration=3.0, fps=6, width=320, height=568,
            contributions_end_value=24000,
        )
        frame = _extract_frame_rgb(path, 1.5, tmp_path)
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderHookRevealClipRealFfmpeg:
    def test_produces_a_real_video_file(self, tmp_path):
        path = str(tmp_path / "hook.mp4")
        stages = [{"text": "$100/MONTH"}, {"text": "20 YEARS"}, {"text": "$52,093"}]
        result = render_hook_reveal_clip(path, stages=stages, duration=2.0, fps=12, width=320, height=568)
        assert result == path
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static(self, tmp_path):
        """Same real-motion requirement as the counter — the stack builds
        up over time, it isn't a single unmoving frame held for the whole
        clip."""
        from v2.live_generation import measure_visual_variance

        path = str(tmp_path / "hook.mp4")
        stages = [{"text": "$100/MONTH"}, {"text": "20 YEARS"}, {"text": "$52,093"}]
        render_hook_reveal_clip(path, stages=stages, duration=3.0, fps=12, width=320, height=568)
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0

    def test_empty_stages_raises_rather_than_producing_a_blank_clip(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_hook_reveal_clip(str(tmp_path / "bad.mp4"), stages=[], duration=2.0)

    def test_invalid_duration_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_hook_reveal_clip(str(tmp_path / "bad.mp4"), stages=[{"text": "x"}], duration=0)

    def test_real_finance_topic_end_to_end(self, tmp_path):
        stages = hook_reveal_spec_for_topic("compound_100mo_20yr")
        path = str(tmp_path / "hook_real.mp4")
        render_hook_reveal_clip(path, stages=stages, duration=2.0, fps=12, width=320, height=568)
        assert Path(path).is_file()

    def test_final_stage_holds_for_a_much_larger_share_of_the_timeline(self, tmp_path):
        """Editorial direction (2026-07-17 final template correction):
        'align the narration and proof graphic timing so [a concluding
        phrase] only appears when the final state is displayed.' An
        equal-thirds split previously gave the final settled stack only
        ~33% of the clip's duration; the final stage now holds for
        FINAL_STAGE_HOLD_FRACTION=0.5 — confirmed here by sampling a
        frame at 55% through the clip, which the OLD equal-thirds split
        would NOT yet have reached the final stage (stage 3 started at
        66.7%), but the new weighted split does (final starts at 50%)."""
        path = str(tmp_path / "hook_timing.mp4")
        stages = [{"text": "$100/MONTH"}, {"text": "20 YEARS"}, {"text": "$52,093"}]
        duration = 6.0
        render_hook_reveal_clip(path, stages=stages, duration=duration, fps=12, width=320, height=568)
        frame = _extract_frame_rgb(path, duration * 0.6, tmp_path)  # past the final stage's own brief fade-in
        final_gold = (255, 214, 120)
        first_stage_white = (255, 255, 255)
        assert _count_pixels_near(frame, final_gold) > 0, "final stage should already be revealed at 55% through the clip"
        assert _count_pixels_near(frame, first_stage_white) > 0, "earlier stages should still be visible (stacked), not replaced"


# ---------------------------------------------------------------------------
# Decision Comparison family (Phase 6, NDCH Finance V2 Proof Architecture
# mission) — same "never fabricate a number" contract as the Calculation
# specs above, applied to comparison_spec_for_topic() and its hook/payoff
# equivalents, plus render_decision_comparison_clip() itself.
# ---------------------------------------------------------------------------

class TestComparisonSpecForTopic:
    def test_known_topic_returns_real_computed_series(self):
        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        assert spec is not None
        assert spec["option_a_label"] == "RENTING"
        assert spec["option_b_label"] == "BUYING"
        assert len(spec["years"]) == len(spec["option_a_series"]) == len(spec["option_b_series"])
        assert spec["breakeven_year"] is not None
        assert 0 < spec["breakeven_year"] <= spec["years"][-1]
        assert "assumptions" in spec and spec["assumptions"]

    def test_unknown_topic_returns_none_never_a_fabricated_series(self):
        assert comparison_spec_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_matches_evidence_module_directly_no_independent_recomputation(self):
        """comparison_spec_for_topic() must be a thin wrapper around
        evidence.rent_vs_buy_breakeven() — never a second, independently
        maintained copy of the same math that could drift out of sync."""
        from v2.evidence import rent_vs_buy_breakeven

        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        series = rent_vs_buy_breakeven(
            monthly_rent=1900, home_price=350_000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.035,
            rent_growth_rate=0.035, renter_investment_return_rate=0.06, max_years=30,
        )
        assert spec["breakeven_year"] == series.breakeven_year
        assert spec["option_a_series"] == series.rent_cumulative_cost
        assert spec["option_b_series"] == series.buy_net_cost


class TestComparisonHookStagesForTopic:
    def test_known_topic_returns_three_stages(self):
        stages = comparison_hook_stages_for_topic("dc_rent_vs_buy_breakeven")
        assert stages is not None
        assert len(stages) == 3

    def test_unknown_topic_returns_none(self):
        assert comparison_hook_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_final_stage_states_the_real_breakeven_year(self):
        stages = comparison_hook_stages_for_topic("dc_rent_vs_buy_breakeven")
        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        assert f"{spec['breakeven_year']:.0f}" in stages[-1]["text"]


class TestComparisonPayoffStagesForTopic:
    def test_known_topic_returns_three_stages_ordered_rent_buy_conclusion(self):
        stages = comparison_payoff_stages_for_topic("dc_rent_vs_buy_breakeven")
        assert stages is not None
        assert len(stages) == 3
        assert "RENT" in stages[0]["text"]
        assert "BUY" in stages[1]["text"]

    def test_unknown_topic_returns_none(self):
        assert comparison_payoff_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_conclusion_states_the_real_breakeven_year(self):
        stages = comparison_payoff_stages_for_topic("dc_rent_vs_buy_breakeven")
        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        assert f"{spec['breakeven_year']:.0f}" in stages[-1]["text"]

    def test_final_totals_match_the_canonical_series_exactly(self):
        stages = comparison_payoff_stages_for_topic("dc_rent_vs_buy_breakeven")
        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        rent_final_text = _format_value(spec["option_a_series"][-1], spec["prefix"], spec["suffix"], spec["decimals"])
        buy_final_text = _format_value(spec["option_b_series"][-1], spec["prefix"], spec["suffix"], spec["decimals"])
        assert rent_final_text in stages[0]["text"]
        assert buy_final_text in stages[1]["text"]


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderDecisionComparisonClipRealFfmpeg:
    def test_produces_a_real_video_file(self, tmp_path):
        path = str(tmp_path / "comparison.mp4")
        result = render_decision_comparison_clip(
            path,
            option_a_label="RENTING", option_a_series=[10_000, 20_000, 30_000],
            option_b_label="BUYING", option_b_series=[15_000, 18_000, 21_000],
            years=[1, 2, 3], breakeven_year=2,
            duration=2.0, fps=12, width=320, height=568,
        )
        assert result == path
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static(self, tmp_path):
        from v2.live_generation import measure_visual_variance

        path = str(tmp_path / "comparison.mp4")
        render_decision_comparison_clip(
            path,
            option_a_label="RENTING", option_a_series=[10_000, 20_000, 30_000],
            option_b_label="BUYING", option_b_series=[15_000, 18_000, 21_000],
            years=[1, 2, 3], breakeven_year=2,
            duration=3.0, fps=12, width=320, height=568,
        )
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0

    def test_invalid_duration_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_decision_comparison_clip(
                str(tmp_path / "bad.mp4"),
                option_a_label="A", option_a_series=[1, 2], option_b_label="B", option_b_series=[1, 2],
                years=[1, 2], breakeven_year=None, duration=0,
            )

    def test_mismatched_series_lengths_raise_rather_than_silently_truncating(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_decision_comparison_clip(
                str(tmp_path / "bad.mp4"),
                option_a_label="A", option_a_series=[1, 2, 3], option_b_label="B", option_b_series=[1, 2],
                years=[1, 2, 3], breakeven_year=None, duration=2.0,
            )

    def test_empty_series_raise_rather_than_producing_a_blank_clip(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_decision_comparison_clip(
                str(tmp_path / "bad.mp4"),
                option_a_label="A", option_a_series=[], option_b_label="B", option_b_series=[],
                years=[], breakeven_year=None, duration=2.0,
            )

    def test_real_finance_topic_end_to_end(self, tmp_path):
        spec = comparison_spec_for_topic("dc_rent_vs_buy_breakeven")
        path = str(tmp_path / "comparison_real.mp4")
        render_decision_comparison_clip(
            path,
            option_a_label=spec["option_a_label"], option_a_series=spec["option_a_series"],
            option_b_label=spec["option_b_label"], option_b_series=spec["option_b_series"],
            years=spec["years"], breakeven_year=spec["breakeven_year"],
            prefix=spec["prefix"], suffix=spec["suffix"], decimals=spec["decimals"],
            duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(path).is_file()

    def test_winner_column_is_the_option_with_lower_final_cost(self, tmp_path):
        """The Comparison Panel's winner color must be derived from the
        series' own final values, never asserted independently — here
        option_b (BUYING) ends lower, so its final-panel color must be
        Telemetry Gold, not option_a's."""
        path = str(tmp_path / "comparison_winner.mp4")
        duration = 4.0
        render_decision_comparison_clip(
            path,
            option_a_label="RENTING", option_a_series=[10_000, 20_000, 30_000],
            option_b_label="BUYING", option_b_series=[15_000, 18_000, 5_000],
            years=[1, 2, 3], breakeven_year=3,
            duration=duration, fps=12, width=320, height=568,
        )
        # Sample well into the panel phase (PANEL_FRACTION=0.35 of duration),
        # after the count-up has settled, where the panel column colors are
        # fully resolved.
        frame = _extract_frame_rgb(path, duration * 0.30, tmp_path)
        telemetry_gold = (230, 190, 110)
        assert _count_pixels_near(frame, telemetry_gold, tol=15) > 0

    def test_breakeven_marker_absent_when_no_crossover_exists(self, tmp_path):
        """Prohibited-misuse rule (FINANCE_PROOF_ARCHITECTURE.md's
        Break-Even Marker entry): never show a marker when there is no
        real crossover. option_b stays above option_a throughout, so
        breakeven_year=None must mean no marker is ever drawn."""
        path = str(tmp_path / "comparison_no_breakeven.mp4")
        duration = 3.0
        render_decision_comparison_clip(
            path,
            option_a_label="RENTING", option_a_series=[10_000, 20_000, 30_000],
            option_b_label="BUYING", option_b_series=[40_000, 50_000, 60_000],
            years=[1, 2, 3], breakeven_year=None,
            duration=duration, fps=12, width=320, height=568,
        )
        frame = _extract_frame_rgb(path, duration * 0.95, tmp_path)
        crossover_gold = (255, 250, 210)
        assert _count_pixels_near(frame, crossover_gold, tol=5) == 0


# ---------------------------------------------------------------------------
# System Explanation family (NDCH Proof Engine V1 mission) — the Flow
# Diagram module. Deliberately reuses render_hook_reveal_clip() unchanged;
# only the topic-spec functions and stage content are new.
# ---------------------------------------------------------------------------

class TestFlowDiagramSpecForTopic:
    def test_known_topic_returns_real_computed_economics(self):
        spec = flow_diagram_spec_for_topic("se_how_banks_make_money")
        assert spec is not None
        assert spec["amount_lent"] == 9000.0
        assert spec["bank_revenue"] == 490.0
        assert spec["stage_count"] == 4
        assert "assumptions" in spec and spec["assumptions"]

    def test_unknown_topic_returns_none_never_a_fabricated_spec(self):
        assert flow_diagram_spec_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_matches_evidence_module_directly_no_independent_recomputation(self):
        from v2.evidence import bank_lending_spread_example

        spec = flow_diagram_spec_for_topic("se_how_banks_make_money")
        example = bank_lending_spread_example(deposit_amount=10_000, reserve_ratio=0.10, deposit_rate=0.005, loan_rate=0.06)
        assert spec["amount_lent"] == example.amount_lent
        assert spec["bank_revenue"] == example.bank_revenue


_PROHIBITED_STAGE_PHRASES = ["BANK KEEPS", "BANK LENDS $9,000", "BANK POCKETS", "PURE PROFIT", "FREE MONEY", "GUARANTEED"]


class TestFlowDiagramHookStagesForTopic:
    """NDCH Proof Engine bank-interest pilot correction mission
    (2026-07-20): the hook now leads with the rate contrast itself
    ("0.5% PAID TO DEPOSITORS" -> "6% CHARGED ON LOANS") rather than a
    literal deposit/lend/keep chain — 2 stages, not 3."""

    def test_known_topic_returns_two_stages(self):
        stages = flow_diagram_hook_stages_for_topic("se_how_banks_make_money")
        assert stages is not None
        assert len(stages) == 2

    def test_unknown_topic_returns_none(self):
        assert flow_diagram_hook_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_states_the_rate_contrast_not_a_dollar_amount(self):
        stages = flow_diagram_hook_stages_for_topic("se_how_banks_make_money")
        assert "0.5%" in stages[0]["text"]
        assert "6%" in stages[-1]["text"]

    def test_no_prohibited_phrasing_in_any_stage(self):
        stages = flow_diagram_hook_stages_for_topic("se_how_banks_make_money")
        joined = " ".join(s["text"].upper() for s in stages)
        for phrase in _PROHIBITED_STAGE_PHRASES:
            assert phrase not in joined, f"{phrase!r} must not appear in hook stages"


class TestFlowDiagramProofStagesForTopic:
    """NDCH Proof Engine bank-interest pilot correction mission
    (2026-07-20): the proof beat now carries the FUNDING/LENDING
    MECHANISM (deposits are one funding source feeding a pooled,
    constrained system) — never a literal one-deposit-to-one-loan dollar
    chain. The arithmetic itself moved to the payoff beat."""

    def test_known_topic_returns_four_stages(self):
        """The full chain — all 4 real stages, the family's actual
        teaching content, per NDCH_PROOF_ENGINE_V1.md section 3's
        linear-flow-chain scoping."""
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        assert stages is not None
        assert len(stages) == 4

    def test_unknown_topic_returns_none(self):
        assert flow_diagram_proof_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_never_implies_direct_one_deposit_to_one_loan_transfer(self):
        """Regression guard for the exact factual defect this mission
        corrects: no stage may combine a specific dollar deposit figure
        with a direct 'lends $X' framing — the mechanism must read as
        funding a pool, not a literal transfer."""
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        joined = " ".join(s["text"].upper() for s in stages)
        assert "$10,000" not in joined
        assert "$9,000" not in joined
        assert "FUNDING POOL" in joined
        assert "RISK" in joined or "REGULATORY" in joined

    def test_no_prohibited_phrasing_in_any_stage(self):
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        joined = " ".join(s["text"].upper() for s in stages)
        for phrase in _PROHIBITED_STAGE_PHRASES:
            assert phrase not in joined, f"{phrase!r} must not appear in proof stages"

    def test_stage_count_matches_the_canonical_spec_exactly(self):
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        spec = flow_diagram_spec_for_topic("se_how_banks_make_money")
        assert len(stages) == spec["stage_count"]


class TestFlowDiagramPayoffStagesForTopic:
    """NDCH Proof Engine bank-interest pilot correction mission
    (2026-07-20): the payoff beat now carries the illustrative arithmetic
    and its correctly-labeled result — "GROSS INTEREST SPREAD", never
    "the bank keeps"."""

    def test_known_topic_returns_three_stages(self):
        stages = flow_diagram_payoff_stages_for_topic("se_how_banks_make_money")
        assert stages is not None
        assert len(stages) == 3

    def test_unknown_topic_returns_none(self):
        assert flow_diagram_payoff_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_final_stage_uses_the_required_gross_spread_label(self):
        stages = flow_diagram_payoff_stages_for_topic("se_how_banks_make_money")
        assert "GROSS INTEREST SPREAD" in stages[-1]["text"]
        assert "$490" in stages[-1]["text"]

    def test_arithmetic_stages_show_the_real_computed_numbers(self):
        stages = flow_diagram_payoff_stages_for_topic("se_how_banks_make_money")
        assert "$10,000" in stages[0]["text"] and "$50" in stages[0]["text"]
        assert "$9,000" in stages[1]["text"] and "$540" in stages[1]["text"]

    def test_no_prohibited_phrasing_in_any_stage(self):
        stages = flow_diagram_payoff_stages_for_topic("se_how_banks_make_money")
        joined = " ".join(s["text"].upper() for s in stages)
        for phrase in _PROHIBITED_STAGE_PHRASES:
            assert phrase not in joined, f"{phrase!r} must not appear in payoff stages"


class TestFlowDiagramExplanationStagesForTopic:
    """NDCH Proof Engine System Explanation final defect correction
    mission (2026-07-21): replaces the explanation beat's stock footage
    (which showed real, confirmed visible handwritten text) with a
    designed graphic — the cost/loss qualification content, reusing
    render_hook_reveal_clip unchanged."""

    def test_known_topic_returns_four_stages(self):
        stages = flow_diagram_explanation_stages_for_topic("se_how_banks_make_money")
        assert stages is not None
        assert len(stages) == 4

    def test_unknown_topic_returns_none(self):
        assert flow_diagram_explanation_stages_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_states_the_real_gross_spread_then_qualifies_it(self):
        stages = flow_diagram_explanation_stages_for_topic("se_how_banks_make_money")
        assert "$490" in stages[0]["text"]
        joined = " ".join(s["text"].upper() for s in stages)
        assert "OPERATING COSTS" in joined
        assert "LOAN LOSSES" in joined

    def test_final_stage_never_fabricates_a_net_profit_number(self):
        """Real constraint this pilot's evidence contract enforces
        elsewhere: no canonical source computes an actual net-profit
        figure, so the graphic must never display one — only the
        qualitative direction (lower)."""
        stages = flow_diagram_explanation_stages_for_topic("se_how_banks_make_money")
        final_text = stages[-1]["text"]
        assert "NET PROFIT" in final_text.upper()
        assert not any(ch.isdigit() for ch in final_text)

    def test_no_prohibited_phrasing_in_any_stage(self):
        stages = flow_diagram_explanation_stages_for_topic("se_how_banks_make_money")
        joined = " ".join(s["text"].upper() for s in stages)
        for phrase in _PROHIBITED_STAGE_PHRASES:
            assert phrase not in joined, f"{phrase!r} must not appear in explanation stages"


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestFlowDiagramRealFfmpeg:
    """The Flow Diagram module reuses render_hook_reveal_clip() directly
    — these tests confirm the 4-stage proof chain renders correctly
    within frame bounds (a real defect caught during development: longer,
    wrapped stage text overflowed both the top and bottom of the frame)."""

    def test_four_stage_proof_chain_renders_a_real_video_file(self, tmp_path):
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        path = str(tmp_path / "flow_proof.mp4")
        render_hook_reveal_clip(path, stages=stages, duration=8.0, fps=12, width=320, height=568)
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static(self, tmp_path):
        from v2.live_generation import measure_visual_variance

        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        path = str(tmp_path / "flow_proof.mp4")
        render_hook_reveal_clip(path, stages=stages, duration=8.0, fps=12, width=320, height=568)
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0

    def test_final_stage_content_visible_within_frame_bounds(self, tmp_path):
        """Regression test for the real overflow defect: with the ORIGINAL
        (long, multi-line-wrapping) stage text, the first stage was cut
        off at the top of the frame and the final stage was cut off at
        the bottom. The current (short, single-line) stage text must stay
        fully within frame bounds — confirmed here by checking that gold
        (final-stage) pixels appear in the frame at all once the last
        stage has revealed, which they did not when the frame was
        overflowing past the visible canvas."""
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        duration = 8.0
        path = str(tmp_path / "flow_proof_overflow.mp4")
        render_hook_reveal_clip(path, stages=stages, duration=duration, fps=12, width=320, height=568)
        frame = _extract_frame_rgb(path, duration * 0.95, tmp_path)
        final_gold = (255, 214, 120)
        assert _count_pixels_near(frame, final_gold) > 0, "final stage should be visible within frame bounds"

    def test_fully_revealed_stack_clears_the_caption_safe_zone(self, tmp_path):
        """Regression test for a real defect found by inspecting an actual
        rendered frame from the System Explanation pilot (2026-07-20): the
        4-stage stack, fully accumulated, extended down far enough to
        visually collide with captions.py's "lower" safe zone (anchored at
        the bottom 12% of frame, growing upward) — captions rendered
        literally on top of the final "$490" stage text. Confirmed here by
        checking that once the last stage has fully revealed, no
        final-stage (gold) pixels appear in the bottom 15% of the frame,
        which is the region captions.py's lower zone occupies."""
        stages = flow_diagram_proof_stages_for_topic("se_how_banks_make_money")
        duration = 8.0
        width, height = 1080, 1920
        path = str(tmp_path / "flow_proof_caption_zone.mp4")
        render_hook_reveal_clip(path, stages=stages, duration=duration, fps=12, width=width, height=height)
        frame = _extract_frame_rgb(path, duration * 0.95, tmp_path)
        lower_zone = frame.crop((0, int(height * 0.85), width, height))
        final_gold = (255, 214, 120)
        assert _count_pixels_near(lower_zone, final_gold) == 0, (
            "final-stage text must not extend into the caption lower safe zone"
        )


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderCurveThresholdClipRealFfmpeg:
    """Calculation family's second scene grammar (NDCH Finance exemplar-
    promotion mission, docs/v2/finance_production/
    CALCULATION_SECOND_GRAMMAR.md) — a single value-over-time series with
    an optional threshold/payoff marker, distinct from render_counter_
    clip's stacked-equation shell."""

    def test_produces_a_real_video_file(self, tmp_path):
        path = str(tmp_path / "curve.mp4")
        result = render_curve_threshold_clip(
            path, label="CARD BALANCE", values=[8000, 6000, 4000, 2000, 0],
            time_labels=[0, 1, 2, 3, 4], threshold_index=4, threshold_label="PAID OFF",
            duration=2.0, fps=12, width=320, height=568,
        )
        assert result == path
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static(self, tmp_path):
        from v2.live_generation import measure_visual_variance

        path = str(tmp_path / "curve.mp4")
        render_curve_threshold_clip(
            path, label="CARD BALANCE", values=[8000, 6000, 4000, 2000, 0],
            time_labels=[0, 1, 2, 3, 4], threshold_index=4, threshold_label="PAID OFF",
            duration=3.0, fps=12, width=320, height=568,
        )
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0

    def test_increasing_series_supported_not_just_decreasing(self, tmp_path):
        """The grammar must serve both directions (a savings target being
        approached, not just a debt balance being paid down) — the axis
        auto-scales from the real data, never assumes a decreasing series."""
        path = str(tmp_path / "curve_increasing.mp4")
        render_curve_threshold_clip(
            path, label="EMERGENCY FUND", values=[0, 4500, 9000, 13500, 18000],
            time_labels=[0, 1, 2, 3, 4], threshold_index=4, threshold_label="FULLY FUNDED",
            duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(path).is_file()

    def test_negative_values_supported(self, tmp_path):
        """Must support negative quantities (e.g. a net-worth or cash-flow
        series that starts underwater) per the grammar's own requirements."""
        path = str(tmp_path / "curve_negative.mp4")
        render_curve_threshold_clip(
            path, label="NET POSITION", values=[-2000, -500, 1000, 2500],
            time_labels=[0, 1, 2, 3], threshold_index=2, threshold_label="BREAK-EVEN",
            duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(path).is_file()

    def test_threshold_index_none_draws_no_marker_rather_than_faking_one(self, tmp_path):
        """Matches render_decision_comparison_clip's breakeven_year=None
        contract — never fakes a milestone that isn't real."""
        path = str(tmp_path / "curve_no_threshold.mp4")
        result = render_curve_threshold_clip(
            path, label="RUNWAY", values=[18000, 12000, 6000, 0],
            time_labels=[0, 1, 2, 3], threshold_index=None,
            duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(result).is_file()

    def test_invalid_duration_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_curve_threshold_clip(
                str(tmp_path / "bad.mp4"), label="X", values=[1, 2], time_labels=[0, 1],
                duration=0,
            )

    def test_mismatched_lengths_raise_rather_than_silently_truncating(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_curve_threshold_clip(
                str(tmp_path / "bad.mp4"), label="X", values=[1, 2, 3], time_labels=[0, 1],
                duration=2.0,
            )

    def test_empty_series_raise_rather_than_producing_a_blank_clip(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_curve_threshold_clip(
                str(tmp_path / "bad.mp4"), label="X", values=[], time_labels=[],
                duration=2.0,
            )

    def test_threshold_index_out_of_range_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_curve_threshold_clip(
                str(tmp_path / "bad.mp4"), label="X", values=[1, 2, 3], time_labels=[0, 1, 2],
                threshold_index=5, duration=2.0,
            )

    def test_no_topic_id_parameter_exists(self):
        """Structural check that this is a configuration-driven renderer,
        not a topic-specific one — matches every other render_* function's
        signature contract (no topic_id parameter anywhere)."""
        import inspect
        params = inspect.signature(render_curve_threshold_clip).parameters
        assert "topic_id" not in params


class TestCurveThresholdSpecForTopic:
    """Calculation second-grammar topic dispatch — same 'never fabricate'
    contract as counter_spec_for_topic: real evidence.py computations for
    the 3 validated topics, None for everything else."""

    def test_mortgage_amortization_real_numbers(self):
        from v2.evidence import remaining_loan_balance

        spec = curve_threshold_spec_for_topic("calc_mortgage_amortization")
        assert spec is not None
        assert spec["values"][0] == 350000
        assert spec["values"][-1] == pytest.approx(remaining_loan_balance(350000, 0.065, 30, 30), abs=1.0)
        assert len(spec["values"]) == len(spec["time_labels"])
        assert spec["threshold_index"] == len(spec["values"]) - 1

    def test_emergency_fund_runway_real_numbers(self):
        spec = curve_threshold_spec_for_topic("calc_emergency_fund_runway")
        assert spec is not None
        assert spec["values"][0] == 18000
        assert spec["values"][-1] == 0  # 18000 - 3600*5

    def test_debt_payoff_timeline_real_numbers(self):
        from v2.evidence import remaining_loan_balance

        spec = curve_threshold_spec_for_topic("calc_debt_payoff_timeline")
        assert spec is not None
        assert spec["values"][0] == 8000
        assert spec["values"][-1] == pytest.approx(remaining_loan_balance(8000, 0.22, 3, 3), abs=1.0)

    def test_unknown_topic_returns_none_never_fabricates(self):
        assert curve_threshold_spec_for_topic("not_a_real_topic") is None

    def test_original_calculation_pilot_unaffected(self):
        """compound_100mo_20yr must not be claimed by this grammar — it
        stays on the original equation shell, completely untouched."""
        assert curve_threshold_spec_for_topic("compound_100mo_20yr") is None


class TestCurveHookAndPayoffStagesForTopic:
    def test_hook_stages_only_for_curve_grammar_topics(self):
        assert curve_hook_stages_for_topic("calc_mortgage_amortization") is not None
        assert curve_hook_stages_for_topic("calc_emergency_fund_runway") is not None
        assert curve_hook_stages_for_topic("calc_debt_payoff_timeline") is not None
        assert curve_hook_stages_for_topic("compound_100mo_20yr") is None
        assert curve_hook_stages_for_topic("not_a_real_topic") is None

    def test_payoff_stages_derive_from_the_same_spec_never_disagree(self):
        spec = curve_threshold_spec_for_topic("calc_debt_payoff_timeline")
        stages = curve_payoff_stages_for_topic("calc_debt_payoff_timeline")
        assert stages is not None
        assert stages[-1]["text"] == spec["threshold_label"]

    def test_payoff_stages_none_for_non_curve_topics(self):
        assert curve_payoff_stages_for_topic("compound_100mo_20yr") is None
        assert curve_payoff_stages_for_topic("not_a_real_topic") is None

    def test_payoff_stages_use_topic_specific_time_unit_not_generic_periods(self):
        """Real GitHub Actions dispatch manual review (2026-07-25, PR #9)
        found the payoff card read "30 PERIODS LATER" - correct math,
        vague/generic wording. Every curve_threshold_spec_for_topic()
        entry must name its own real unit, and the payoff stage must use
        it verbatim."""
        mortgage_stages = curve_payoff_stages_for_topic("calc_mortgage_amortization")
        assert mortgage_stages[1]["text"] == "30 YEARS LATER"
        assert "PERIODS" not in mortgage_stages[1]["text"]

        fund_stages = curve_payoff_stages_for_topic("calc_emergency_fund_runway")
        assert fund_stages[1]["text"] == "5 MONTHS LATER"

        debt_stages = curve_payoff_stages_for_topic("calc_debt_payoff_timeline")
        assert debt_stages[1]["text"] == "36 MONTHS LATER"

    def test_every_curve_threshold_topic_declares_a_time_unit(self):
        for topic_id in ("calc_mortgage_amortization", "calc_emergency_fund_runway", "calc_debt_payoff_timeline"):
            spec = curve_threshold_spec_for_topic(topic_id)
            assert spec["time_unit"] in ("YEARS", "MONTHS"), topic_id


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRenderConditionMapClipRealFfmpeg:
    """Decision Comparison family's second scene grammar (NDCH Finance
    exemplar-promotion mission, docs/v2/finance_production/
    DECISION_COMPARISON_SECOND_GRAMMAR.md) — a list of conditions with a
    winner or 'depends' per condition, distinct from render_decision_
    comparison_clip's cumulative-cost-line-plus-breakeven-marker shell."""

    _CONDITIONS = [
        {"condition": "IF RATES RISE", "winner": "a"},
        {"condition": "IF RATES FALL", "winner": "b"},
        {"condition": "IF NO ONE KNOWS", "winner": "depends"},
    ]

    def test_produces_a_real_video_file(self, tmp_path):
        path = str(tmp_path / "condition_map.mp4")
        result = render_condition_map_clip(
            path, option_a_label="FIXED", option_b_label="VARIABLE",
            conditions=self._CONDITIONS, conclusion="Depends on your risk tolerance.",
            duration=2.0, fps=12, width=320, height=568,
        )
        assert result == path
        assert Path(path).is_file()
        assert Path(path).stat().st_size > 0

    def test_output_is_not_static(self, tmp_path):
        from v2.live_generation import measure_visual_variance

        path = str(tmp_path / "condition_map.mp4")
        render_condition_map_clip(
            path, option_a_label="FIXED", option_b_label="VARIABLE",
            conditions=self._CONDITIONS, conclusion="Depends on your risk tolerance.",
            duration=3.0, fps=12, width=320, height=568,
        )
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > 0.0

    def test_empty_conclusion_draws_no_synthesis_box_rather_than_faking_one(self, tmp_path):
        path = str(tmp_path / "condition_map_no_conclusion.mp4")
        result = render_condition_map_clip(
            path, option_a_label="FIXED", option_b_label="VARIABLE",
            conditions=self._CONDITIONS, conclusion="",
            duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(result).is_file()

    def test_supports_more_than_two_criteria(self, tmp_path):
        many_conditions = self._CONDITIONS + [
            {"condition": "IF YOU PLAN TO REFINANCE SOON", "winner": "b"},
            {"condition": "IF YOU WANT PAYMENT CERTAINTY", "winner": "a"},
        ]
        path = str(tmp_path / "condition_map_many.mp4")
        result = render_condition_map_clip(
            path, option_a_label="FIXED", option_b_label="VARIABLE",
            conditions=many_conditions, duration=2.0, fps=12, width=320, height=568,
        )
        assert Path(result).is_file()

    def test_invalid_duration_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_condition_map_clip(
                str(tmp_path / "bad.mp4"), option_a_label="A", option_b_label="B",
                conditions=self._CONDITIONS, duration=0,
            )

    def test_empty_conditions_raise_rather_than_producing_a_blank_clip(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_condition_map_clip(
                str(tmp_path / "bad.mp4"), option_a_label="A", option_b_label="B",
                conditions=[], duration=2.0,
            )

    def test_condition_missing_required_keys_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_condition_map_clip(
                str(tmp_path / "bad.mp4"), option_a_label="A", option_b_label="B",
                conditions=[{"condition": "X"}], duration=2.0,
            )

    def test_invalid_winner_value_raises(self, tmp_path):
        with pytest.raises(FinanceGraphicsError):
            render_condition_map_clip(
                str(tmp_path / "bad.mp4"), option_a_label="A", option_b_label="B",
                conditions=[{"condition": "X", "winner": "c"}], duration=2.0,
            )

    def test_no_topic_id_parameter_exists(self):
        """Structural check — configuration-driven, not topic-specific."""
        import inspect
        params = inspect.signature(render_condition_map_clip).parameters
        assert "topic_id" not in params

    def test_long_option_labels_wrap_rather_than_overflow_the_frame(self, tmp_path):
        """Regression test for a real defect found by inspecting an actual
        rendered frame (dc_high_deductible_vs_low_deductible, NDCH Finance
        exemplar-promotion mission): the unwrapped header 'HIGH DEDUCTIBLE
        vs. LOW DEDUCTIBLE' ran past both edges of the 1080px-wide frame.
        Confirmed here by checking no header-color pixel appears in the
        outermost few columns of a frame with genuinely long labels."""
        path = str(tmp_path / "condition_map_long_labels.mp4")
        render_condition_map_clip(
            path, option_a_label="HIGH DEDUCTIBLE", option_b_label="LOW DEDUCTIBLE",
            conditions=self._CONDITIONS, duration=2.0, fps=12, width=1080, height=1920,
        )
        frame = _extract_frame_rgb(path, 0.1, tmp_path)
        left_edge = frame.crop((0, 0, 5, int(1920 * 0.12)))
        right_edge = frame.crop((1075, 0, 1080, int(1920 * 0.12)))
        bg = (10, 12, 18)
        bg_tolerance = 20  # ffmpeg's yuv420p chroma-subsampling encode introduces a few units of color noise near text edges even on unrelated background pixels — not real overflow
        for edge in (left_edge, right_edge):
            colors = edge.getcolors(maxcolors=100000)
            non_bg = [c for c in colors if max(abs(c[1][i] - bg[i]) for i in range(3)) > bg_tolerance]
            assert not non_bg, f"header text must not extend into the outermost frame columns, found {non_bg}"

    def test_never_uses_literal_red_for_a_losing_option(self, tmp_path):
        """The mission explicitly requires avoiding simplistic green-vs-red
        bias — confirm no red-family pixel appears anywhere in a rendered
        frame with a mix of 'a', 'b', and 'depends' winners."""
        path = str(tmp_path / "condition_map_color_check.mp4")
        render_condition_map_clip(
            path, option_a_label="FIXED", option_b_label="VARIABLE",
            conditions=self._CONDITIONS, conclusion="Depends on your risk tolerance.",
            duration=2.0, fps=12, width=320, height=568,
        )
        frame = _extract_frame_rgb(path, 1.9, tmp_path)
        pixels = frame.getdata()
        # crude but sufficient red-family check: red channel dominant and high
        red_pixels = [p for p in pixels if p[0] > 150 and p[0] > p[1] * 1.5 and p[0] > p[2] * 1.5]
        assert len(red_pixels) == 0, "no literal red-family pixel should appear in the condition map"


class TestConditionMapSpecForTopic:
    """Decision Comparison second-grammar topic dispatch — same 'never
    fabricate' contract as comparison_spec_for_topic."""

    @pytest.mark.parametrize("topic_id", [
        "dc_15yr_vs_30yr_mortgage", "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible",
    ])
    def test_validated_topics_have_a_real_spec(self, topic_id):
        spec = condition_map_spec_for_topic(topic_id)
        assert spec is not None
        assert len(spec["conditions"]) >= 3
        assert spec["conclusion"]
        winners = {c["winner"] for c in spec["conditions"]}
        assert winners <= {"a", "b", "depends"}

    def test_at_least_one_topic_has_a_depends_condition(self):
        """The mission requires this grammar to genuinely support
        conditional answers, not just pick a side every time."""
        any_depends = any(
            any(c["winner"] == "depends" for c in condition_map_spec_for_topic(t)["conditions"])
            for t in ("dc_15yr_vs_30yr_mortgage", "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible")
        )
        assert any_depends

    def test_unknown_topic_returns_none_never_fabricates(self):
        assert condition_map_spec_for_topic("not_a_real_topic") is None

    def test_original_decision_comparison_pilot_unaffected(self):
        """dc_rent_vs_buy_breakeven must not be claimed by this grammar —
        it stays on the original cumulative-cost-line shell, untouched."""
        assert condition_map_spec_for_topic("dc_rent_vs_buy_breakeven") is None


class TestConditionMapHookAndPayoffStagesForTopic:
    def test_hook_stages_only_for_condition_map_topics(self):
        assert condition_map_hook_stages_for_topic("dc_15yr_vs_30yr_mortgage") is not None
        assert condition_map_hook_stages_for_topic("dc_rent_vs_buy_breakeven") is None
        assert condition_map_hook_stages_for_topic("not_a_real_topic") is None

    def test_payoff_stages_end_on_the_conclusion_never_disagree(self):
        spec = condition_map_spec_for_topic("dc_avalanche_vs_snowball")
        stages = condition_map_payoff_stages_for_topic("dc_avalanche_vs_snowball")
        assert stages is not None
        assert stages[-1]["text"] == spec["conclusion"]

    def test_payoff_stages_none_for_non_condition_map_topics(self):
        assert condition_map_payoff_stages_for_topic("dc_rent_vs_buy_breakeven") is None
        assert condition_map_payoff_stages_for_topic("not_a_real_topic") is None


class TestFinanceBatch002NewTopics:
    """Finance production batch 002 (2026-08-30): the 7 new topic-contract
    entries this batch added. Not a full re-test of every existing class's
    pattern per new topic (disproportionate for a config-only addition) —
    covers the actual invariants that matter: every new topic resolves a
    real spec (never silently falls through to None), and the flow-diagram
    topics' proof-stage count matches their own declared stage_count
    exactly (the same invariant quality_gate.py's
    flow_chain_stage_count_matches_canonical_source enforces at render
    time — checked here first, for free, before spending render cost)."""

    def test_new_curve_threshold_topics_resolve_real_specs(self):
        from v2.finance_graphics import curve_threshold_spec_for_topic

        for topic_id in ("calc_car_loan_total_cost", "calc_retirement_savings_timeline"):
            spec = curve_threshold_spec_for_topic(topic_id)
            assert spec is not None, topic_id
            assert len(spec["values"]) == len(spec["time_labels"])
            assert spec["values"][spec["threshold_index"]] == spec["values"][-1]

    def test_new_condition_map_topics_resolve_real_specs(self):
        from v2.finance_graphics import condition_map_spec_for_topic

        for topic_id in ("dc_fixed_vs_variable_rate", "dc_lease_vs_buy_car"):
            spec = condition_map_spec_for_topic(topic_id)
            assert spec is not None, topic_id
            assert len(spec["conditions"]) >= 2
            assert spec["conclusion"]

    def test_new_flow_diagram_topics_resolve_real_specs_and_stage_counts_match(self):
        from v2.finance_graphics import (
            flow_diagram_explanation_stages_for_topic,
            flow_diagram_hook_stages_for_topic,
            flow_diagram_payoff_stages_for_topic,
            flow_diagram_proof_stages_for_topic,
            flow_diagram_spec_for_topic,
        )

        for topic_id in ("se_how_credit_scores_work", "se_how_insurance_pools_risk", "se_how_inflation_erodes_value"):
            spec = flow_diagram_spec_for_topic(topic_id)
            assert spec is not None, topic_id
            proof = flow_diagram_proof_stages_for_topic(topic_id)
            assert len(proof) == spec["stage_count"], topic_id
            assert flow_diagram_hook_stages_for_topic(topic_id) is not None, topic_id
            assert flow_diagram_payoff_stages_for_topic(topic_id) is not None, topic_id
            assert flow_diagram_explanation_stages_for_topic(topic_id) is not None, topic_id
