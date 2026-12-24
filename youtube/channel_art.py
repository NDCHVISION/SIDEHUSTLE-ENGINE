"""
youtube/channel_art.py
Banners for the three channel pages, in the same look as the videos and covers.

YouTube shows one 2560x1440 picture four ways: the whole of it on a TV, a 2560x423 strip on
a wide desktop, 1855x423 on a tablet, and 1546x423 on a phone. Everything that must be read
sits inside the middle 1546x423; the objects at the sides are a bonus for wide screens.

On phones and desktops the profile picture sits right under the banner, so the logo is not
repeated there; it appears above the words only in the full TV picture.

    python youtube/channel_art.py            # writes assets/channel_art/banner_<channel>.jpg
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import heroes
import studio_render as sr

W, H = 2560, 1440
SAFE = (1546, 423)
OUT = Path(__file__).resolve().parent.parent / "assets" / "channel_art"

# tagline: two lines, the second in the channel's metal. sub: what is on the channel.
ART = {
    "finance": {"lines": ("KNOW THE NUMBERS.", "KEEP THE MONEY."), "sub": "PAYCHECKS   ·   CARDS   ·   CARS   ·   HOMES   ·   TAXES",
                "left": [("card", 520, 265, 8)], "right": [("coins", 520, 2270, 0)], "far": [("house", 640, 500, -505), ("gauge", 700, 2060, 500)]},
    "tech": {"lines": ("YOUR PHONE. YOUR DATA.", "YOUR MONEY."), "sub": "SCAMS   ·   PASSWORDS   ·   PHONES   ·   WI-FI   ·   PRIVACY",
             "left": [("phone_alert", 560, 240, 24)], "right": [("padlock", 540, 2320, 12)], "far": [("router", 760, 520, -500), ("camera", 640, 2040, 520)]},
    "luxury": {"lines": ("THE WORLD OF WEALTH,", "DECODED."), "sub": "OLD MONEY   ·   FIVE STARS   ·   PRIVATE ROOMS   ·   QUIET RULES",
               "left": [("watch", 600, 240, 16)], "right": [("bell", 560, 2310, 6)], "far": [("suitcase", 760, 520, -500), ("key", 620, 2050, 530)]},
}


def _place(frame: np.ndarray, name: str, size: int, cx: float, cy: float, deg: float, dim: float = 1.0) -> None:
    obj = heroes.at_angle(heroes.frames(name, size), deg)
    if dim < 1:
        obj = np.concatenate([obj[..., :3] * dim, obj[..., 3:]], axis=2)
    glow = sr._glow(obj, 0.95)
    sr._add(frame, cv2.resize(glow, (int(size * sr.GLOW_ROOM),) * 2), cx, cy)
    sr.blit(frame, obj, cx, cy)


def banner(channel: str) -> Image.Image:
    art, brand = ART[channel], sr.BRAND[channel]
    mid = H / 2
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    frame = np.empty((H, W, 3), np.float32)
    frame[:] = np.array(brand["base"], np.float32)
    for cx in (0.09 * W, 0.91 * W):                                  # light pools at the sides, a dark centre for the words
        r = np.sqrt(((xx - cx) / (W * 0.30)) ** 2 + ((yy - mid) / (H * 0.62)) ** 2)
        frame += np.clip(1 - r, 0, 1)[..., None] ** 1.8 * np.array(brand["glow"], np.float32) * 0.95
    grid = np.zeros((H, W), np.float32)
    grid[(int(mid) % 90)::90, :] = grid[:, 10::90] = 1
    frame += (grid * (0.25 + 0.75 * np.abs(xx / W - 0.5) * 2))[..., None] * np.array(brand["accent"][1], np.float32) * 0.045
    frame += np.random.default_rng(4).normal(0, 1.2, (H, W, 1))
    frame = np.clip(frame, 0, 255).astype(np.uint8)
    sr._dust(brand, {"w": W, "h": H}, 70)(frame, 1.0)
    for name, size, cx, dy in art["far"]:                            # only a TV shows these
        _place(frame, name, size, cx, mid + dy, 14 if cx < W / 2 else -24, 0.55)
    for name, size, cx, dy in art["left"]:
        _place(frame, name, size, cx, mid + dy, 9)
    for name, size, cx, dy in art["right"]:
        _place(frame, name, size, cx, mid + dy, -20)

    pad = 40
    top, bottom = art["lines"]
    spec = brand["display"]
    size = 170
    while True:                                                      # the same size for both lines, as large as the phone crop allows
        f = sr._font(spec, size)
        lead = size * (1.08 if spec[0].startswith("Playfair") else 1.16)
        if max(f.getlength(t, features=f.feat) for t in (top, bottom)) <= SAFE[0] - 2 * pad and lead * 2 + 74 <= SAFE[1] - 56:
            break
        size -= 2
    small = sr._font(("Montserrat-Variable.ttf", 700), 33)
    box = (SAFE[0] + 200, SAFE[1] + 200)
    block = lead * 2 + 74
    y0 = (box[1] - block) / 2 - size * 0.10
    runs = [((box[0] - f.getlength(top, features=f.feat)) / 2, y0, top, f, (255, 255, 255)),
            ((box[0] - f.getlength(bottom, features=f.feat)) / 2, y0 + lead, bottom, f, brand["accent"]),
            ((box[0] - small.getlength(art["sub"])) / 2, (box[1] + block) / 2 - 36, art["sub"], small, (206, 200, 190))]
    sr.blit(frame, sr._paint(box, runs, 26, 0), W / 2, mid)
    sr.blit(frame, sr._mark(190), W / 2, mid - 400)                  # a TV has no profile picture beside the banner
    return Image.fromarray(frame)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for ch in ART:
        im = banner(ch)
        p = OUT / f"banner_{ch}.jpg"
        im.save(p, "JPEG", quality=94, subsampling=0)
        print(p, p.stat().st_size // 1024, "KB")
