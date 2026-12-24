"""
youtube/covers.py
Designed 1280x720 covers for the long-form videos, in the NDCH look, for free.

Three layouts that differ enough for YouTube's Test & Compare to learn something:
  A  the 3D object on the black stage, headline left   (the look of the Shorts covers)
  B  a real photo graded to the brand, headline over its dark side
  C  headline across the full width, the object rising behind it out of the photo

Every cover carries the NDCH mark, top right, clear of the length badge (owner's rule).
longform.render_thumbnail falls back to the older plain layouts if this fails.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

import heroes
import studio_render as sr

W, H = 1280, 720
LAY = {**sr.LAYOUT["long"], "w": W, "h": H, "cap_y": 1.4}
REST = -9.0                       # the angle the object faces the viewer best


def _photo(path: str | None) -> np.ndarray | None:
    if not path or not Path(path).exists():
        return None
    try:
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    except OSError:
        return None
    return np.asarray(ImageOps.fit(im, (W, H), Image.LANCZOS, centering=(0.5, 0.36)))


def _headline(text: str, brand: dict, w: int, h: int, size: int, align: str, max_lines: int = 4) -> np.ndarray:
    return sr.display_text(text, brand, w, h, size, align, max_lines=max_lines)


def _object(frame: np.ndarray, name: str, size: int, cx: float, cy: float, glow: float = 1.0) -> None:
    obj = heroes.at_angle(heroes.frames(name, size), REST)
    sr._add(frame, cv2.resize(sr._glow(obj, glow), (int(size * sr.GLOW_ROOM),) * 2), cx, cy)
    sr.blit(frame, obj, cx, cy)


def _graded(photo: np.ndarray, brand: dict) -> np.ndarray:
    g = sr.Grade(brand, LAY)
    return g(photo, g.lut(photo), 0)


def render_cover(photo_path: str | None, text: str, variant: str, channel: str, hero: str, out_path: str) -> str:
    brand = sr.BRAND.get(channel, sr.BRAND["finance"])
    photo = _photo(photo_path)
    stage = sr._backdrop(brand, LAY, 0.5)
    if variant == "B" and photo is not None:
        frame = _graded(photo, brand)
        x = np.linspace(0, 1, W, dtype=np.float32)
        shade = np.clip((x - 0.30) / 0.42, 0, 1) ** 1.2 * 0.92 + 0.08     # near black on the left, open on the right
        frame = (frame * shade[None, :, None] + np.array(brand["base"], np.float32) * (1 - shade[None, :, None])).astype(np.uint8)
        head = _headline(text, brand, 690, 600, 210, "left", 4)
        sr.blit(frame, head, 54 + 345, H / 2)
    elif variant == "C":
        if photo is not None:
            frame = cv2.GaussianBlur(_graded(photo, brand), (0, 0), 9)
            frame = cv2.addWeighted(frame, 0.50, sr._backdrop(brand, LAY, 0.36, 0.5), 0.70, 0)
        else:
            frame = sr._backdrop(brand, LAY, 0.36, 0.5)
        _object(frame, hero, 610, W / 2, 262)
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        frame = (frame * (1 - 0.90 * np.clip((y - 0.48) / 0.30, 0, 1))).astype(np.uint8)
        head = _headline(text, brand, 1170, 300, 250, "center", 2)
        sr.blit(frame, head, W / 2, H - 40 - (head.shape[0] - 120) / 2)
    else:
        frame = stage.copy()
        sr._dust(brand, LAY, 30)(frame, 1.0)
        _object(frame, hero, 700, W * 0.755, H * 0.52)
        head = _headline(text, brand, 630, 600, 230, "left", 4)
        sr.blit(frame, head, 50 + 315, H / 2)
    sr.blit(frame, sr._mark(104), W - 84, 78)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(frame).save(out_path, "JPEG", quality=93, subsampling=0)      # well under YouTube's 2 MB
    return out_path


def render_short_cover(text: str, channel: str, hero: str, out_path: str) -> str:
    """A 1080x1920 cover: the opening frame of a Short, held still. Everything stays inside the
    middle 2:3, which is all the Shorts grid shows."""
    brand, lay = sr.BRAND.get(channel, sr.BRAND["finance"]), sr.LAYOUT["short"]
    w, h = lay["w"], lay["h"]
    frame = sr._backdrop(brand, lay, 0.58)
    sr._dust(brand, lay)(frame, 1.0)
    head = sr.display_text(text, brand, lay["hook_w"], 560, 230)
    top = 420
    sr.blit(frame, sr._mark(170), w / 2, 290)
    sr.blit(frame, head, w / 2, top + (head.shape[0] - 120) / 2)
    y = top + head.shape[0] - 120 + 470
    _object(frame, hero, 980, w / 2, min(y, 1230))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(frame).save(out_path, "JPEG", quality=93, subsampling=0)
    return out_path
