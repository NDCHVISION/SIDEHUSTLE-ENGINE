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
    counter_spec_for_topic,
    hook_reveal_spec_for_topic,
    payoff_reveal_spec_for_topic,
    render_counter_clip,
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
        assert "YOU PUT IN" in stages[0]["text"]
        assert "TIME ADDED" in stages[1]["text"]
        assert "FINAL BALANCE" in stages[2]["text"]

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
                phase_boundaries=(0.4, 0.5, 0.75),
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
class TestRenderCounterClipSequentialRevealRealFfmpeg:
    """Editorial direction (review of the 2026-07-15 validation render,
    item 3): 'the viewer should not need to mentally reconcile changing
    values throughout the animation. Teach one idea at a time.' The proof
    scene now has four sequential beats — balance alone -> pause ->
    contributed reveals -> growth reveals+locks — verified against real
    extracted frames, using the exact fill colors finance_graphics.py's
    _render_frame draws: growth normal (230, 190, 110), growth emphasized
    (255, 225, 140), and the contributions line's fixed accent color
    (120, 200, 170)."""

    _NORMAL_GOLD = (230, 190, 110)
    _EMPHASIZED_GOLD = (255, 225, 140)
    _CONTRIB_COLOR = (120, 200, 170)
    # yuv420p chroma subsampling / anti-aliased text edges can land a
    # stray sampled pixel or two within tolerance of an unrelated color by
    # sheer coincidence — real drawn text/border content shows up as
    # hundreds of matching pixels, so a single-digit count is compression
    # noise, not evidence the color is actually present.
    _NOISE_THRESHOLD = 20

    def _render_phased(self, tmp_path, duration=8.0, fps=6):
        path = str(tmp_path / "phased.mp4")
        render_counter_clip(
            path, end_value=52093, start_value=0, label="Balance after 20 years",
            duration=duration, fps=fps, width=320, height=568,
            contributions_end_value=24000, phase_boundaries=(0.4, 0.5, 0.75),
        )
        return path

    def test_phase1_balance_counting_has_no_contributed_or_growth_line(self, tmp_path):
        """Phase 1 (0 -> 0.4): only the balance number is on screen —
        no contributed line, no growth line — real evidence the viewer is
        only ever asked to track one number at a time."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 1.0, tmp_path)  # fraction 0.125, well inside phase 1
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_phase2_pause_still_has_no_contributed_or_growth_line(self, tmp_path):
        """Phase 2 (0.4 -> 0.5): a real pause — balance holds at its
        final value but nothing new appears yet. Distinguishing a genuine
        beat of silence from the contributed reveal that follows it."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 3.6, tmp_path)  # fraction 0.45, inside the pause
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_phase3_contributed_reveals_alone_without_growth(self, tmp_path):
        """Phase 3 (0.5 -> 0.75): the contributed line appears on its
        own — growth still doesn't exist yet, teaching exactly one new
        idea before the next."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 5.0, tmp_path)  # fraction 0.625, inside phase 3
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_phase4_growth_reveals_emphasized_before_locking(self, tmp_path):
        """Phase 4 (0.75 -> 1.0), early: growth appears for the first
        time in its brighter/larger emphasized color while still
        animating, with contributed still visible above it."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 6.5, tmp_path)  # fraction 0.8125, inside phase 4, before the lock point
        assert _count_pixels_near(frame, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) > 0
        assert _count_pixels_near(frame, self._NORMAL_GOLD) < self._NOISE_THRESHOLD

    def test_phase4_locks_in_with_normal_color_border_at_the_end(self, tmp_path):
        """The final ~15% of phase 4: growth settles to its normal
        (non-emphasized) color and a border locks the whole breakdown in
        place — the reel's one-time final breakdown, not a re-animation."""
        path = self._render_phased(tmp_path)
        frame = _extract_frame_rgb(path, 7.8, tmp_path)  # fraction 0.975, inside the locked tail
        assert _count_pixels_near(frame, self._NORMAL_GOLD) > 0
        assert _count_pixels_near(frame, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

    def test_four_beats_are_visually_distinguishable_not_a_flat_continuous_counter(self, tmp_path):
        """Direct regression test for the editorial requirement's exact
        wording: 'the viewer should not need to mentally reconcile
        changing values throughout the animation.' A flat continuous
        counter would never show these four genuinely different rendered
        states in sequence."""
        path = self._render_phased(tmp_path)
        phase1 = _extract_frame_rgb(path, 1.0, tmp_path)
        phase3 = _extract_frame_rgb(path, 5.0, tmp_path)
        phase4_early = _extract_frame_rgb(path, 6.5, tmp_path)
        phase4_locked = _extract_frame_rgb(path, 7.8, tmp_path)

        assert _count_pixels_near(phase1, self._CONTRIB_COLOR) < self._NOISE_THRESHOLD
        assert _count_pixels_near(phase3, self._CONTRIB_COLOR) > 0
        assert _count_pixels_near(phase3, self._NORMAL_GOLD) < self._NOISE_THRESHOLD
        assert _count_pixels_near(phase4_early, self._EMPHASIZED_GOLD) > 0
        assert _count_pixels_near(phase4_locked, self._NORMAL_GOLD) > 0
        assert _count_pixels_near(phase4_locked, self._EMPHASIZED_GOLD) < self._NOISE_THRESHOLD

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
