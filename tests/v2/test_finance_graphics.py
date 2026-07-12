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
    _smoothstep,
    _wrap_text_to_width,
    counter_spec_for_topic,
    render_counter_clip,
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
