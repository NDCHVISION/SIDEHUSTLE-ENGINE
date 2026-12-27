"""Captions and thumbnails must never fall back to Pillow's tiny bitmap font.

If no system bold font is installed, the bundled Anton is used instead, so a
runner image change can't quietly ship unreadable captions past the gate.
"""
import os
import sys
from pathlib import Path

from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
import generate_video  # noqa: E402
import longform  # noqa: E402


def test_bundled_font_ships_with_the_repo():
    assert generate_video.BUNDLED_FONT.exists()


def test_caption_font_without_system_fonts_is_scalable(monkeypatch):
    monkeypatch.setattr(os.path, "exists", lambda p: False)
    font = generate_video._get_font(72)
    assert isinstance(font, ImageFont.FreeTypeFont)
    assert font.size == 72


def test_thumbnail_font_without_system_fonts_is_scalable(monkeypatch):
    monkeypatch.setattr(Path, "exists", lambda self: False)
    font = longform._font(96)
    assert isinstance(font, ImageFont.FreeTypeFont)
    assert font.size == 96
