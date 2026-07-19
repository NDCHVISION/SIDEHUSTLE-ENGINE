"""
tests/v2/test_visual_text_screening.py
Tests for youtube/v2/visual_text_screening.py — the NDCH Finance V2
Canonical Evidence Contract mission's lightweight (non-OCR) text-presence
heuristic for supporting footage.

Run: python -m pytest tests/v2/test_visual_text_screening.py -v
"""

import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from v2.finance_graphics import _get_font
from v2.visual_text_screening import (
    DEFAULT_REJECT_THRESHOLD,
    DEFAULT_REVIEW_THRESHOLD,
    TextPresenceEstimate,
    estimate_text_presence,
    estimate_text_presence_in_video,
)

_HAS_FFMPEG = shutil.which("ffmpeg") is not None


def _blank_gradient_image() -> Image.Image:
    img = Image.new("RGB", (400, 700), (120, 110, 90))
    draw = ImageDraw.Draw(img)
    for y in range(700):
        shade = 100 + int(20 * (y / 700))
        draw.line([(0, y), (400, y)], fill=(shade, shade - 10, shade - 30))
    return img


def _clock_face_image() -> Image.Image:
    img = Image.new("RGB", (400, 700), (60, 60, 60))
    draw = ImageDraw.Draw(img)
    draw.ellipse([50, 250, 350, 550], outline=(255, 255, 255), width=6)
    draw.line([200, 400, 200, 300], fill=(255, 255, 255), width=6)
    draw.line([200, 400, 280, 420], fill=(255, 255, 255), width=4)
    return img


def _multilingual_calendar_text_image() -> Image.Image:
    """Simulates the real confirmed defect: a calendar frame with visible
    multi-language day-of-week labels ("Donnerstag / Jeudi / Jueves /
    Giovedì / Donderdag")."""
    img = Image.new("RGB", (400, 700), (200, 200, 190))
    draw = ImageDraw.Draw(img)
    font = _get_font(28)
    lines = ["Donnerstag", "Jeudi", "Jueves", "Giovedi", "Donderdag", "Thursday"]
    y = 280
    for line in lines:
        draw.text((20, y), line, fill=(20, 20, 20), font=font)
        y += 34
    return img


class TestEstimateTextPresence:
    def test_blank_gradient_has_zero_confidence(self):
        result = estimate_text_presence(_blank_gradient_image())
        assert result.confidence == 0.0
        assert result.requires_human_review is False

    def test_clock_face_has_zero_confidence(self):
        """A real-world high-contrast edge (a clock's rim, its hands)
        must not be mistaken for text — this is exactly the kind of
        supporting footage Finance videos are supposed to use."""
        result = estimate_text_presence(_clock_face_image())
        assert result.confidence == 0.0
        assert result.requires_human_review is False

    def test_multilingual_calendar_text_flagged(self):
        """Regression test for the real, confirmed defect: a calendar
        frame with visible multi-language day labels must be flagged."""
        result = estimate_text_presence(_multilingual_calendar_text_image())
        assert result.confidence >= DEFAULT_REVIEW_THRESHOLD
        assert result.requires_human_review is True

    def test_confidence_is_between_zero_and_one(self):
        result = estimate_text_presence(_multilingual_calendar_text_image())
        assert 0.0 <= result.confidence <= 1.0

    def test_custom_review_threshold_is_respected(self):
        result = estimate_text_presence(_multilingual_calendar_text_image(), review_threshold=0.99)
        assert result.requires_human_review is False  # confidence never reaches 0.99


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestEstimateTextPresenceInVideo:
    def test_no_valid_frames_returns_zero_confidence_not_a_crash(self, tmp_path):
        bad_path = str(tmp_path / "not_a_real_video.mp4")
        Path(bad_path).write_bytes(b"not a real video file")
        result = estimate_text_presence_in_video(bad_path, [0.5, 1.0])
        assert result.confidence == 0.0
        assert result.requires_human_review is False

    def test_real_rendered_clip_with_text_is_flagged(self, tmp_path):
        from v2.finance_graphics import render_hook_reveal_clip

        # Uses the module's own real render path so this exercises real
        # ffmpeg frame extraction end to end, not just synthetic PIL images.
        path = str(tmp_path / "hook.mp4")
        render_hook_reveal_clip(
            path, stages=[{"text": "RENT $1,900/MONTH"}], duration=1.5, fps=12, width=320, height=568,
        )
        result = estimate_text_presence_in_video(path, [0.5, 1.0])
        # The graphic itself is text (large white numbers on black) — a
        # real, non-synthetic confirmation that genuine on-screen text
        # registers non-trivial confidence with this heuristic.
        assert result.confidence > 0.0
