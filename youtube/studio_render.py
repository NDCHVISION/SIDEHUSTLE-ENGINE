"""
youtube/studio_render.py
The NDCH video look, for Shorts (9:16) and long-form sections (16:9).

Why it exists (Studio, Dec 23, 2026): 59 to 67% of people swiped the Shorts away and
those who stayed watched about half. The covers looked premium; the first second of
the video was system type in a grey box over plain stock footage. So:

  * Opening: the cover's look, moving, from frame one (a 3D object or a graded shot,
    with the hook set large in the channel's type).
  * Footage: graded to one brand look, evened out for exposure, cut on the voice, and
    each clip used once before any repeats.
  * Captions in the channel's type; amounts and percentages get a big counting number.
  * A subscribe moment, original music and effects (youtube/sound.py).

Everything is free: numpy, OpenCV, Pillow, ffmpeg, open fonts and our own 3D objects.
generate_video.py falls back to the older renderer if anything here fails.
"""

from __future__ import annotations

import functools
import math
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

import heroes
import screens
import sound
from media_quality import caption_chunks

FPS = 30
ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
MARK = ROOT / "assets" / "shorts_covers" / "ndch_mark_flat_gold.png"

# (file, variable-font weight or None)
BRAND: dict[str, dict[str, Any]] = {
    "finance": {
        "name": "NDCH FINANCE", "display": ("Anton-Regular.ttf", None), "caption": ("Anton-Regular.ttf", None),
        "caps": True, "accent": ((255, 226, 120), (214, 142, 26)), "base": (9, 8, 7), "glow": (150, 92, 20),
        "shadow": (0.92, 0.98, 1.10), "light": (1.07, 1.00, 0.88), "sat": 0.80, "display_scale": 1.0,
    },
    "tech": {
        "name": "NDCH TECH", "display": ("ArchivoBlack-Regular.ttf", None), "caption": ("ArchivoBlack-Regular.ttf", None),
        "caps": True, "accent": ((92, 246, 255), (0, 190, 232)), "base": (4, 8, 14), "glow": (0, 84, 120),
        "shadow": (0.80, 1.00, 1.22), "light": (0.98, 1.02, 1.04), "sat": 0.78, "display_scale": 0.80,
    },
    "luxury": {
        "name": "NDCH LUXURY", "display": ("PlayfairDisplay-Variable.ttf", 900), "caption": ("Montserrat-Variable.ttf", 800),
        "caps": True, "accent": ((250, 222, 160), (198, 142, 66)), "base": (10, 8, 6), "glow": (120, 78, 34),
        "shadow": (1.02, 0.97, 0.94), "light": (1.08, 1.00, 0.86), "sat": 0.76, "display_scale": 0.92,
    },
}

LAYOUT = {
    # y values are fractions of the height; Shorts keep clear of the player's buttons and title
    "short": {"w": 1080, "h": 1920, "cap": 120, "cap_y": 0.655, "cap_w": 920, "num": 340, "num_y": 0.40,
              "hook_y": 0.215, "hook_w": 930, "hook_h": 520, "hero": 1120, "hero_y": 0.565, "shot": 2.3, "pill_y": 0.765},
    "long": {"w": 1920, "h": 1080, "cap": 72, "cap_y": 0.875, "cap_w": 1300, "num": 250, "num_y": 0.42,
             "hook_y": 0.50, "hook_w": 850, "hook_h": 640, "hero": 900, "hero_y": 0.50, "shot": 4.6, "pill_y": 0.70},
}


# ---------------------------------------------------------------------------
# Type
# ---------------------------------------------------------------------------

@functools.lru_cache(maxsize=256)
def _font(spec: tuple[str, int | None], size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONTS / spec[0]), size)
    if spec[1]:
        f.set_variation_by_axes([spec[1]])
    # Playfair's default figures are old-style ("$20" sits low); ask for full-height ones.
    f.feat = ["lnum"] if spec[0].startswith("Playfair") and features.check("raqm") else None
    return f


def _gradient(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    ramp = np.linspace(0, 1, max(h, 1))[:, None]
    # a bright band in the upper third reads as metal
    shine = np.exp(-((ramp - 0.30) / 0.16) ** 2) * 0.35
    rows = np.array(top)[None] * (1 - ramp) + np.array(bottom)[None] * ramp
    rows = rows + (255 - rows) * shine
    return Image.fromarray(np.repeat(rows[:, None, :].astype(np.uint8), max(w, 1), axis=1), "RGB")


def _premult(img: Image.Image) -> np.ndarray:
    a = np.asarray(img, dtype=np.float32)
    return np.concatenate([a[..., :3] * (a[..., 3:] / 255.0), a[..., 3:]], axis=2)


def _paint(size: tuple[int, int], runs: list[tuple[float, float, str, Any, Any]], shadow: int, stroke: int) -> np.ndarray:
    """runs: (x, y, text, font, fill) with fill an RGB tuple or a (top, bottom) gradient."""
    w, h = size
    shade = Image.new("L", size, 0)
    d = ImageDraw.Draw(shade)
    for x, y, t, f, _ in runs:
        d.text((x, y + shadow * 0.25), t, font=f, features=f.feat, fill=255, stroke_width=stroke + 2, stroke_fill=255)
    blur = shade.filter(ImageFilter.GaussianBlur(shadow))
    soft = np.minimum(255, np.asarray(blur, dtype=np.float32) * 1.5)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.putalpha(Image.fromarray(soft.astype(np.uint8)))
    d = ImageDraw.Draw(out)
    if stroke:
        for x, y, t, f, _ in runs:
            d.text((x, y), t, font=f, features=f.feat, fill=(0, 0, 0, 255), stroke_width=stroke, stroke_fill=(0, 0, 0, 235))
    for x, y, t, f, fill in runs:
        if isinstance(fill[0], tuple):
            m = Image.new("L", size, 0)
            ImageDraw.Draw(m).text((x, y), t, font=f, features=f.feat, fill=255)
            box = m.getbbox()
            if box:
                g = _gradient(box[2] - box[0], box[3] - box[1], *fill)
                out.paste(g, box[:2], m.crop(box))
        else:
            d.text((x, y), t, font=f, features=f.feat, fill=(*fill, 255))
    return _premult(out)


def _fit(text: str, spec, max_w: int, max_h: int, max_size: int, min_size: int = 40, lead: float = 1.02,
         max_lines: int = 4) -> tuple[list[str], Any]:
    """Largest size at which the words fill the box; breaks lines evenly, never inside a word."""
    words = text.split()
    best = ([text], _font(spec, min_size))
    for size in range(max_size, min_size - 1, -4):
        f = _font(spec, size)
        width = lambda s: f.getlength(s, features=f.feat)
        for n in range(1, min(max_lines, len(words)) + 1):
            if n * size * lead > max_h:
                break
            lines = _balance(words, n, width)
            if lines and max(width(x) for x in lines) <= max_w:
                return lines, f
    return best


def _balance(words: list[str], n: int, width) -> list[str] | None:
    """Split into n lines with the shortest possible longest line."""
    @functools.lru_cache(None)
    def go(i: int, k: int) -> tuple[float, tuple[str, ...]]:
        if k == 1:
            s = " ".join(words[i:])
            return width(s), (s,)
        best: tuple[float, tuple[str, ...]] = (1e9, ())
        for j in range(i + 1, len(words) - k + 2):
            s = " ".join(words[i:j])
            rest = go(j, k - 1)
            m = max(width(s), rest[0])
            if rest[1] and m < best[0]:
                best = (m, (s, *rest[1]))
        return best
    return list(go(0, n)[1]) or None


def display_text(text: str, brand: dict, max_w: int, max_h: int, max_size: int, align: str = "center",
                 accent_last: bool = True, max_lines: int = 4) -> np.ndarray:
    """The cover's headline: white, with the last line (or half) in the channel's metal."""
    text = re.sub(r"\s+", " ", text.replace("#Shorts", "")).strip()
    if brand["caps"]:
        text = text.upper()
    scale = brand["display_scale"]
    lines, f = _fit(text, brand["display"], max_w, max_h, int(max_size * scale), max_lines=max_lines)
    lead = f.size * (1.04 if brand["display"][0].startswith("Playfair") else 1.12)
    pad = 60
    w, h = max_w + pad * 2, int(lead * len(lines) + pad * 2)
    split = max(1, math.ceil(len(lines) / 2)) if len(lines) > 1 else 0
    runs = []
    for i, line in enumerate(lines):
        lw = f.getlength(line, features=f.feat)
        x = pad + (max_w - lw) / 2 if align == "center" else pad
        gold = accent_last and i >= split
        runs.append((x, pad + i * lead - f.size * 0.08, line, f, brand["accent"] if gold else (255, 255, 255)))
    return _paint((w, h), runs, 26, 0)


def caption_image(words: list[str], active: int, brand: dict, lay: dict) -> np.ndarray:
    texts = [w.upper() if brand["caps"] else w for w in words]
    f = _font(brand["caption"], int(lay["cap"] * (1.0 if brand["caption"][0].startswith("Anton") else 0.80)))
    space = f.getlength(" ", features=f.feat) * (1.25 if brand["caption"][0].startswith("Anton") else 1.0)
    widths = [f.getlength(t, features=f.feat) for t in texts]
    rows: list[list[int]] = [[]]
    cur = 0.0
    for i, w in enumerate(widths):
        if rows[-1] and cur + space + w > lay["cap_w"]:
            rows.append([])
            cur = 0.0
        cur += (space if rows[-1] else 0) + w
        rows[-1].append(i)
    lead, pad = f.size * 1.22, 46
    W, H = lay["cap_w"] + 2 * pad, int(lead * len(rows) + 2 * pad)
    runs = []
    for r, idx in enumerate(rows):
        total = sum(widths[i] for i in idx) + space * (len(idx) - 1)
        x = (W - total) / 2
        for i in idx:
            runs.append((x, pad + r * lead - f.size * 0.1, texts[i], f, brand["accent"] if i == active else (255, 255, 255)))
            x += widths[i] + space
    return _paint((W, H), runs, 16, 3)


# ---------------------------------------------------------------------------
# Compositing
# ---------------------------------------------------------------------------

def blit(frame: np.ndarray, rgba: np.ndarray, cx: float, cy: float, scale: float = 1.0, alpha: float = 1.0) -> None:
    """Draw a premultiplied sprite centred at (cx, cy), in place."""
    if alpha <= 0.003:
        return
    if abs(scale - 1) > 0.002:
        rgba = cv2.resize(rgba, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    h, w = rgba.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if X1 <= X0 or Y1 <= Y0:
        return
    s = rgba[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    roi = frame[Y0:Y1, X0:X1]
    out = roi * (1 - s[..., 3:] * (alpha / 255.0)) + s[..., :3] * alpha
    frame[Y0:Y1, X0:X1] = np.clip(out, 0, 255).astype(np.uint8)


def ease_out(u: float, p: float = 3) -> float:
    return 1 - (1 - min(max(u, 0), 1)) ** p


def back_out(u: float, s: float = 1.6) -> float:
    u = min(max(u, 0), 1) - 1
    return 1 + (s + 1) * u ** 3 + s * u ** 2


class Grade:
    """One brand look over any stock clip: evened exposure, split tone, vignette, grain."""

    def __init__(self, brand: dict, lay: dict):
        s = brand["sat"]
        lum = np.array([0.299, 0.587, 0.114])
        self.sat = (np.eye(3) * s + np.outer(np.ones(3), lum) * (1 - s)).astype(np.float32)
        x = np.linspace(0, 1, 256)
        curve = x + 0.16 * np.sin(2 * math.pi * (x - 0.5)) / 2 * -1 * -1 * 0.55 - 0.012 * (1 - x)
        curve = np.clip(curve, 0, 1)
        self.base = []
        for c in range(3):
            tone = brand["shadow"][c] * (1 - x) + brand["light"][c] * x
            self.base.append(np.clip(curve * tone, 0, 1))
        w, h = lay["w"], lay["h"]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.sqrt(((xx / w - 0.5) / 0.78) ** 2 + ((yy / h - 0.47) / 0.80) ** 2)
        vig = 1 - 0.32 * np.clip((r - 0.42) / 0.6, 0, 1) ** 1.6
        low = 1 - 0.24 * np.clip((yy / h - (lay["cap_y"] - 0.14)) / 0.14, 0, 1)       # quiet area behind captions
        self.mask = np.repeat((np.clip(vig * low, 0, 1) * 255).astype(np.uint8)[..., None], 3, axis=2)
        rng = np.random.default_rng(5)
        self.grain = [np.repeat(cv2.resize(rng.normal(0, 7, (h // 2, w // 2)).astype(np.float32), (w, h))[..., None], 3, 2)
                      for _ in range(3)]
        self.grain = [(np.clip(g, 0, 40).astype(np.uint8), np.clip(-g, 0, 40).astype(np.uint8)) for g in self.grain]

    def lut(self, first: np.ndarray) -> np.ndarray:
        """Lift dark clips and calm bright ones toward the same middle."""
        luma = float(cv2.cvtColor(cv2.resize(first, (96, 96)), cv2.COLOR_RGB2GRAY).mean()) / 255
        gamma = float(np.clip(math.log(0.48) / math.log(min(max(luma, 0.05), 0.92)), 0.58, 1.45))
        x = np.linspace(0, 1, 256) ** gamma
        return np.stack([np.interp(x, np.linspace(0, 1, 256), b) * 255 for b in self.base], 1).astype(np.uint8)[None]

    def __call__(self, img: np.ndarray, lut: np.ndarray, n: int) -> np.ndarray:
        img = cv2.LUT(cv2.transform(img, self.sat), lut)
        img = cv2.multiply(img, self.mask, scale=1 / 255)
        up, down = self.grain[n % 3]
        return cv2.subtract(cv2.add(img, up), down)


class Clip:
    """Reads one stock clip forward, resized once to a little more than the frame."""

    ROOM = 1.14          # spare picture for camera moves

    def __init__(self, path: str, lay: dict):
        self.cap = cv2.VideoCapture(path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        self.seconds = self.n / self.fps
        self.lay, self.i, self.last, self.used = lay, -1, None, 0.0
        ok, f = self.cap.read()
        if not ok:
            raise ValueError(f"unreadable clip {path}")
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        self.W, self.H = int(lay["w"] * self.ROOM) // 2 * 2, int(lay["h"] * self.ROOM) // 2 * 2

    def _shape(self, f: np.ndarray) -> np.ndarray:
        h, w = f.shape[:2]
        k = max(self.W / w, self.H / h)
        nw, nh = max(int(round(w * k)), self.W), max(int(round(h * k)), self.H)
        f = cv2.resize(f, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        x, y = (nw - self.W) // 2, int((nh - self.H) * 0.34)    # people's heads sit high in a frame
        return cv2.cvtColor(f[y:y + self.H, x:x + self.W], cv2.COLOR_BGR2RGB)

    def at(self, t: float) -> np.ndarray:
        want = int(t * self.fps) % self.n
        if want < self.i or want > self.i + 90:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, want)
            self.i = want - 1
        if want == self.i and self.last is not None:
            return self.last
        ok = True
        while self.i < want - 1 and ok:
            ok = self.cap.grab()
            self.i += 1
        ok, f = self.cap.read()
        self.i += 1
        if ok:
            self.last = self._shape(f)
        elif self.last is None:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.i = 0
            self.last = self._shape(self.cap.read()[1])
        return self.last


# ---------------------------------------------------------------------------
# Edit plan
# ---------------------------------------------------------------------------

NUMBER = re.compile(r"^[\"'“‘(]*(\$?)(\d[\d,]*(?:\.\d+)?)([KkMmBb]?)(%?)(\+?)[\"'”’).,!?:;]*$")
SCALES = {"thousand", "million", "billion", "trillion"}
UNITS = {"percent": "%"}


def number_moments(words: list[dict], start: float, gap: float = 5.0, limit: int = 5) -> list[dict]:
    """Amounts and percentages worth a big number, spaced out, largest claims first come first."""
    out: list[dict] = []
    for i, w in enumerate(words):
        m = NUMBER.match(w["word"])
        if not m or w["start"] < start:
            continue
        nxt = re.sub(r"[^a-z]", "", words[i + 1]["word"].lower()) if i + 1 < len(words) else ""
        prefix, body, suffix = m.group(1), m.group(2), m.group(3).upper() + m.group(4) + m.group(5)
        value = float(body.replace(",", ""))
        end = w["end"]
        if nxt in SCALES:
            suffix, end = f" {nxt.upper()}", words[i + 1]["end"]
        elif nxt in UNITS:
            suffix, end = "%", words[i + 1]["end"]
        if not (prefix or "%" in suffix or nxt in SCALES):
            continue
        if out and w["start"] - out[-1]["start"] < gap:
            continue
        out.append({"start": w["start"], "end": end, "prefix": prefix, "value": value, "suffix": suffix,
                    "decimals": len(body.split(".")[1]) if "." in body else 0, "words": 2 if nxt in SCALES or nxt in UNITS else 1})
        if len(out) >= limit:
            break
    return out


def number_text(m: dict, u: float) -> str:
    v = m["value"] * u
    return f"{m['prefix']}{v:,.{m['decimals']}f}{m['suffix']}"


def _no_orphans(chunks: list[dict], max_chars: int) -> list[dict]:
    """A lone "it." flashing by reads as a mistake; it joins the caption before it."""
    out: list[dict] = []
    for c in chunks:
        if out and len(c["words"]) == 1 and len(c["words"][0]["word"]) <= 5:
            prev = out[-1]["words"]
            text = " ".join(w["word"] for w in prev + c["words"])
            if len(text) <= max_chars and not re.search(r"[.!?]$", prev[-1]["word"]) and c["start"] - out[-1]["end"] < 0.4:
                out[-1] = {**out[-1], "words": prev + c["words"], "end": c["end"]}
                continue
        out.append(dict(c))
    return out


def _luma(clip) -> float:
    return float(np.mean([cv2.cvtColor(cv2.resize(clip.at(clip.seconds * u), (96, 96)), cv2.COLOR_RGB2GRAY).mean()
                          for u in (0.15, 0.5)])) / 255


def _lead_with_the_strongest(clips: list) -> None:
    """The first shot decides the swipe. If it is flat or dark and one of the next three isn't, they trade places."""
    def punch(c) -> float:
        g = cv2.cvtColor(cv2.resize(c.at(min(0.6, c.seconds / 2)), (160, 160)), cv2.COLOR_RGB2GRAY)
        return float(g.std())
    if len(clips) < 2 or punch(clips[0]) >= 34:
        return
    scores = [punch(c) for c in clips[1:4]]
    if max(scores) >= 44:
        j = 1 + scores.index(max(scores))
        clips[0], clips[j] = clips[j], clips[0]


def plan_cuts(words: list[dict], start: float, total: float, target: float, clips: int) -> list[float]:
    """Cut times that land on the start of a word, sentence starts first."""
    span = max(total - start, 0.1)
    count = max(1, round(span / target))
    if clips and count > clips and span / clips <= target * 1.45:
        count = clips                                   # each clip once, slightly longer shots
    step = span / count
    marks = []
    for i, w in enumerate(words):
        prev = words[i - 1]["word"] if i else "."
        marks.append((w["start"], 0.0 if re.search(r"[.!?…][\"'”’)]*$", prev) else 0.16 if re.search(r"[,;:]$", prev) else 0.32))
    cuts = [start]
    for k in range(1, count):
        want = start + k * step
        near = [(abs(t - want) + cost * step * 0.7, t) for t, cost in marks
                if cuts[-1] + step * 0.45 < t < total - step * 0.45 and abs(t - want) < step * 0.5]
        cuts.append(min(near)[1] if near else want)
    return cuts


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

def _backdrop(brand: dict, lay: dict, cy: float, cx: float | None = None) -> np.ndarray:
    """The covers' black stage: a pool of brand light and a faint grid."""
    w, h = lay["w"], lay["h"]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt((xx - w * (cx if cx is not None else 0.5 if h > w else 0.76)) ** 2 + ((yy - h * cy) * (0.92 if h > w else 1.0)) ** 2) / (min(w, h) * 0.78)
    pool = np.clip(1 - r, 0, 1)[..., None] ** 1.9
    img = np.array(brand["base"], np.float32) + pool * np.array(brand["glow"], np.float32) * 0.85
    grid = np.zeros((h, w), np.float32)
    grid[::90, :] = grid[:, ::90] = 1
    img += (grid * np.clip(1 - yy / h * 1.7, 0, 1))[..., None] * np.array(brand["accent"][1], np.float32) * 0.055
    img += np.random.default_rng(2).normal(0, 1.3, (h, w, 1))                         # stops banding
    return np.clip(img, 0, 255).astype(np.uint8)


def _dust(brand: dict, lay: dict, n: int = 46):
    rng = np.random.default_rng(9)
    p = np.stack([rng.uniform(0, lay["w"], n), rng.uniform(0, lay["h"], n), rng.uniform(14, 60, n), rng.uniform(1.4, 4.2, n),
                  rng.uniform(0.15, 0.7, n)], 1)

    def draw(frame: np.ndarray, t: float) -> None:
        layer = np.zeros((lay["h"] // 2, lay["w"] // 2, 3), np.uint8)
        for x, y, v, size, a in p:
            yy = (y - v * t * 2.2) % lay["h"]
            cv2.circle(layer, (int(x / 2), int(yy / 2)), max(1, int(size / 2)), [int(c * a) for c in brand["accent"][0]], -1, cv2.LINE_AA)
        layer = cv2.GaussianBlur(layer, (0, 0), 1.2)
        cv2.add(frame, cv2.resize(layer, (lay["w"], lay["h"])), dst=frame)
    return draw


def _mark(width: int) -> np.ndarray:
    im = Image.open(MARK).convert("RGBA")
    im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    pad = Image.new("RGBA", (im.width + 40, im.height + 40), (0, 0, 0, 0))
    pad.alpha_composite(im, (20, 20))
    glow = pad.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.8))
    base = Image.new("RGBA", pad.size, (0, 0, 0, 0))
    base.putalpha(glow)
    base.alpha_composite(pad)
    return _premult(base)


def _pill(brand: dict, pressed: bool) -> np.ndarray:
    """The subscribe moment: logo, channel name, button."""
    f1, f2 = _font(("Montserrat-Variable.ttf", 800), 40), _font(("Montserrat-Variable.ttf", 800), 34)
    label = "SUBSCRIBED" if pressed else "SUBSCRIBE"
    nw, bw = f1.getlength(brand["name"], features=f1.feat), f2.getlength("SUBSCRIBED", features=f2.feat) + 64
    W, H = int(118 + nw + 34 + bw + 24), 112
    S = 24
    im = Image.new("RGBA", (W + 2 * S, H + 2 * S), (0, 0, 0, 0))
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([S, S + 6, S + W, S + H + 6], 56, fill=210)
    im.putalpha(sh.filter(ImageFilter.GaussianBlur(11)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([S, S, S + W, S + H], 56, fill=(14, 13, 13, 255), outline=(*brand["accent"][1], 255), width=3)
    m = Image.open(MARK).convert("RGBA").resize((68, 63), Image.LANCZOS)
    im.alpha_composite(m, (S + 28, S + 24))
    d.text((S + 116, S + H / 2), brand["name"], font=f1, fill=(255, 255, 255, 255), anchor="lm")
    x0 = S + 118 + nw + 34
    fill = (62, 62, 64, 255) if pressed else (*brand["accent"][0], 255)
    d.rounded_rectangle([x0, S + 20, x0 + bw, S + H - 20], 36, fill=fill)
    d.text((x0 + bw / 2, S + H / 2), label, font=f2, fill=(255, 255, 255, 255) if pressed else (12, 10, 8, 255), anchor="mm")
    return _premult(im)


GLOW_ROOM = 1.6


def _glow(rgba: np.ndarray, strength: float) -> np.ndarray:
    """Light spilling off an object's bright parts, as something to add to the frame.
    Comes back GLOW_ROOM times the object's size, so the light fades out before its edge."""
    small = cv2.resize(rgba[..., :3], None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    m = int(round(small.shape[0] * (GLOW_ROOM - 1) / 2))
    small = cv2.copyMakeBorder(small, m, m, m, m, cv2.BORDER_CONSTANT)
    hot = np.clip(small - 96, 0, 255) * 1.5
    return np.clip(cv2.GaussianBlur(hot, (0, 0), 15) * strength, 0, 255)


def _add(frame: np.ndarray, img: np.ndarray, cx: float, cy: float) -> None:
    h, w = img.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, frame.shape[1]), min(y0 + h, frame.shape[0])
    if X1 > X0 and Y1 > Y0:
        part = img[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.uint8)
        frame[Y0:Y1, X0:X1] = cv2.add(frame[Y0:Y1, X0:X1], part)


def render(footage: list[str], words: list[dict], voice_path: str, out_path: str, channel: str, *,
           video_format: str = "short", hook: str = "", hero: str | None = None, chapter: str = "", chapter_no: int = 0,
           subscribe: bool | None = None, music: bool = True, seed: int = 0, tail: float = 0.4,
           shot_seconds: float | None = None, encode_preset: str = "medium",
           graphics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Render one Short, or one long-form section. Returns what was done, for the log."""
    brand, lay = BRAND.get(channel, BRAND["finance"]), LAYOUT[video_format]
    W, H, short = lay["w"], lay["h"], video_format == "short"
    if not words:
        raise ValueError("no word timings")
    voice = sound.read_audio(voice_path)
    total = max(len(voice) / sound.SR, words[-1]["end"]) + tail
    clips = []
    for p in footage:
        try:
            clips.append(Clip(p, lay))
        except (ValueError, cv2.error) as exc:
            print(f"[studio_render] Skipping clip: {exc}")
    if not clips:
        raise ValueError("no usable footage")
    lit = [c for c in clips if _luma(c) > 0.075]           # a near-black clip is a hole in the video
    if len(lit) >= max(4, len(clips) // 2):
        clips = lit
    if video_format == "short":
        _lead_with_the_strongest(clips)

    # -- opening ----------------------------------------------------------
    title = hook or chapter
    opening = 0.0
    if title:
        want = 2.0 if short else 2.8
        starts = [w["start"] for w in words if want * 0.7 <= w["start"] <= want * 1.35]
        opening = min(starts, key=lambda t: abs(t - want)) if starts else min(want, total * 0.3)
    fr = heroes.frames(hero, lay["hero"]) if title and hero else None
    align = "center" if short else "left"
    head = display_text(title, brand, lay["hook_w"], lay["hook_h"], 250 if short else 270, align) if title else None
    stage, dust = (_backdrop(brand, lay, lay["hero_y"]), _dust(brand, lay)) if fr else (None, None)
    mark = _mark(118 if short else 96)
    corner = _mark(74 if short else 66)
    kicker = None
    if chapter and chapter_no:
        f = _font(("Montserrat-Variable.ttf", 800), 40)
        kicker = _paint((400, 120), [(60, 34, f"PART {chapter_no}", f, brand["accent"])], 10, 0)

    # -- cuts -------------------------------------------------------------
    grade = Grade(brand, lay)
    first = opening if fr else 0.0
    cuts = plan_cuts(words, first, total, shot_seconds or lay["shot"], len(clips))
    if not fr and title and cuts[1:] and cuts[1] < opening * 0.8:
        cuts.pop(1)                                    # hold the first shot under the headline
    shots = []
    for i, c in enumerate(cuts):
        k = i % len(clips)
        clip, end = clips[k], cuts[i + 1] if i + 1 < len(cuts) else total
        need = end - c
        # skip the first moments of a stock clip (camera settling) when there is room
        at = clip.used if clip.used else min(0.6, max(0.0, clip.seconds - need - 0.1))
        if at + need > clip.seconds:
            at = max(0.0, clip.seconds - need)
        clip.used = at + need
        shots.append({"clip": clip, "from": at, "start": c, "end": end, "move": (i * 7 + seed) % 5, "lut": None,
                      "sentence": any(abs(w["start"] - c) < 0.02 and (j == 0 or re.search(r"[.!?…][\"'”’)]*$", words[j - 1]["word"]))
                                      for j, w in enumerate(words))})

    # -- captions and numbers ---------------------------------------------
    # Whole words in display type wait until the headline has had its moment.
    nums = number_moments(words, opening + 0.2, 3.4 if short else 8.0, 6 if short else 5)
    cards = screens.schedule(graphics or [], words, opening + 0.3, total)      # one big thing on screen at a time
    nums = [m for m in nums if not any(g["start"] - 1.4 < m["start"] < g["end"] for g in cards)]
    chunks = _no_orphans(caption_chunks(words, 3 if short else 5, 18 if short else 34), 23 if short else 40)
    for m in nums:
        m["hide"] = [c for c in chunks if c["start"] <= m["start"] < c["end"] and len(c["words"]) <= m["words"] + 1]
        m["until"] = min(max(m["end"] + 0.75, m["start"] + 1.35), total)
        f = _fit(number_text(m, 1), brand["display"], lay["hook_w"], 420, int(lay["num"] * brand["display_scale"]), max_lines=1)[1]
        m["font"] = f
    hidden = {id(c) for m in nums for c in m["hide"]}
    cap_cache: dict[tuple[int, int], np.ndarray] = {}

    pill_at = None
    if subscribe if subscribe is not None else short:
        quiet = [w["start"] for j, w in enumerate(words) if j and re.search(r"[.!?…]$", words[j - 1]["word"])
                 and total * 0.5 <= w["start"] <= total - 3.2
                 and not any(g["start"] - 2.9 < w["start"] < g["end"] for g in cards)]
        pill_at = min(quiet, key=lambda t: abs(t - total * 0.64)) if quiet else (total * 0.64 if total > 12 and not cards else None)
    pills = (_pill(brand, False), _pill(brand, True)) if pill_at is not None else None

    # -- sound ------------------------------------------------------------
    fx: list[tuple[float, np.ndarray, float]] = []
    if title:
        fx.append((0.0, sound.impact(), 0.55 if chapter_no < 2 else 0.30))
    if fr:
        fx.append((max(opening - 0.30, 0), sound.whoosh(0.42, seed), 0.34))
    for i, s in enumerate(shots[1:], 1):
        if s["sentence"] and s["move"] in (1, 3):
            fx.append((max(s["start"] - 0.16, 0), sound.whoosh(0.30, seed + i), 0.15 if short else 0.10))
    for m in nums:
        fx += [(m["start"] + 0.05 * j, sound.tick(), 0.12) for j in range(6)] + [(m["start"] + 0.32, sound.impact(), 0.22)]
    for g in cards:
        fx.append((max(g["start"] - 0.10, 0), sound.whoosh(0.30, seed), 0.16))
    if pill_at is not None:
        fx.append((pill_at + 1.05, sound.chime(), 0.13))
    wav = str(Path(out_path).with_suffix(".mix.wav"))
    sound.mix(voice, total, sound.music_bed(channel, seed) if music else None, fx, wav)

    # -- frames -----------------------------------------------------------
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    n = int(round(total * FPS))
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", encode_preset, "-crf", "17",
         "-maxrate", "24M", "-bufsize", "48M", "-pix_fmt", "yuv420p", "-profile:v", "high",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709",
         "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest", "-movflags", "+faststart", out_path],
        stdin=subprocess.PIPE)
    si, ci = 0, 0
    hx, hy = (W / 2, H * lay["hero_y"]) if short else (W * 0.76, H * lay["hero_y"])
    fit = 1.0
    if fr and short:                                       # the object gets the room the headline leaves it
        rows = np.where(heroes.at_angle(fr, -9.0)[..., 3].max(axis=1) > 40)[0]
        up, down = lay["hero"] / 2 - rows[0], rows[-1] - lay["hero"] / 2
        ceiling = max(H * lay["hook_y"], 212 + (head.shape[0] - 120) / 2) + head.shape[0] / 2 - 42
        floor = H * 0.835
        fit = min(1.0, (floor - ceiling) / (up + down))
        hy = min(max(hy, ceiling + up * fit), floor - down * fit)
    tx = W / 2 if short else W * 0.055 + lay["hook_w"] / 2 + 60
    try:
        for i in range(n):
            t = i / FPS
            on_stage = fr is not None and t < opening
            if on_stage:
                frame = stage.copy()
                dust(frame, t)
                # spins in from frame one, already readable, then settles and drifts
                u = min(t / 0.85, 1)
                deg = 40 - 46 * ease_out(u, 3) - 9.5 * max(0, t - 0.55) / max(opening - 0.55, 0.3)
                obj = heroes.at_angle(fr, deg)
                k = fit * (1.12 - 0.12 * ease_out(t / 0.5) + 0.04 * t / max(opening, 0.1))
                out = (t - (opening - 0.20)) / 0.20
                if out > 0:                                    # push through the object into the footage
                    k *= 1 + 1.5 * out ** 2
                small = _glow(obj, 0.85)
                size = int(obj.shape[1] * k * GLOW_ROOM)
                _add(frame, cv2.resize(small, (size, size)), hx, hy)
                blit(frame, obj, hx, hy + 6 * math.sin(t * 2.2), k)
                if out > 0:
                    b = int(3 + 26 * out) | 1
                    frame = cv2.blur(frame, (b, b))
            else:
                while si + 1 < len(shots) and t >= shots[si + 1]["start"] - 1e-6:
                    si += 1
                s = shots[si]
                local, dur = t - s["start"], max(s["end"] - s["start"], 0.05)
                src = s["clip"].at(s["from"] + local)
                if s["lut"] is None:
                    s["lut"] = grade.lut(src)
                u = local / dur
                z = {0: 1.0 + 0.085 * u, 1: 1.10 - 0.08 * u, 2: 1.05, 3: 1.0 + 0.085 * u, 4: 1.05}[s["move"]]
                if local < 0.30:                               # every cut lands with a small push
                    z += (0.085 if si or fr else 0.16) * (1 - ease_out(local / 0.30))
                px = {2: -1, 4: 1}.get(s["move"], 0) * (u - 0.5) * 0.9
                sw, sh = src.shape[1], src.shape[0]
                vw, vh = sw / Clip.ROOM / z, sh / Clip.ROOM / z
                cx, cy = sw / 2 + px * (sw - vw) / 2, sh / 2
                a = W / vw
                frame = cv2.warpAffine(src, np.float32([[a, 0, W / 2 - cx * a], [0, a, H / 2 - cy * a]]), (W, H),
                                       flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                if si and s["sentence"] and s["move"] in (1, 3) and local < 0.14:       # whip on a new thought
                    b = int(W * 0.11 * (1 - local / 0.14)) | 1
                    frame = cv2.blur(frame, (b, 1))
                frame = grade(frame, s["lut"], i)
                if fr is not None and t - opening < 0.16:      # the flash that carries the push through
                    f = 1 - (t - opening) / 0.16
                    frame = cv2.addWeighted(frame, 1, np.full_like(frame, brand["accent"][0]), 0.18 * f * f, 0)

            # headline
            leave = opening - 0.02 if fr else opening + 0.12       # off the stage before the footage lands
            if head is not None and t < leave:
                a = 1 - max(0, t - leave + 0.20) / 0.20
                if fr is None:
                    dim = np.clip(1 - 0.42 * a, 0, 1)
                    frame = cv2.convertScaleAbs(frame, alpha=float(dim))
                k = 1.10 - 0.10 * ease_out(t / 0.22) + 0.015 * t
                # Shorts: logo, then the headline under it, however many lines it runs to
                y = max(H * lay["hook_y"], 212 + (head.shape[0] - 120) / 2) if short else H * lay["hook_y"]
                blit(frame, head, tx, y, k, max(a, 0))
                top = y - head.shape[0] / 2
                if short:
                    blit(frame, mark, W / 2, max(top - 22, 126), 1.0, max(a, 0))
                elif kicker is not None:
                    blit(frame, kicker, W * 0.055 + 200, top + 6, 1.0, max(a, 0) * ease_out(t / 0.3))

            # big number
            m = next((x for x in nums if x["start"] <= t < x["until"]), None)
            if m is not None:
                e = t - m["start"]
                fade = min(1, (m["until"] - t) / 0.16)
                frame = cv2.convertScaleAbs(frame, alpha=1 - 0.40 * min(1, e / 0.12) * fade)
                txt = number_text(m, ease_out(e / 0.42, 4) if e < 0.42 else 1)
                f = m["font"]
                full = f.getlength(number_text(m, 1), features=f.feat)
                box = (int(full + 160), int(f.size * 1.45 + 80))
                img = _paint(box, [((box[0] - f.getlength(txt, features=f.feat)) / 2, 40, txt, f, brand["accent"])], 24, 0)
                blit(frame, img, W / 2, H * lay["num_y"], 0.82 + 0.18 * back_out(e / 0.26) + 0.03 * e, fade)

            # a graphic: the menu path, document or list being described
            g = next((x for x in cards if x["start"] <= t < x["end"]), None)
            if g is not None:
                e = t - g["start"]
                a = min(1, e / 0.18, (g["end"] - t) / 0.20)
                frame = cv2.addWeighted(frame, 1 - 0.75 * a, cv2.blur(frame, (31, 31)), 0.30 * a, 0)
                k = screens.rows_shown(g, t)
                if g.get("_drawn") != k:
                    g["_drawn"], g["_card"] = k, screens.panel(g, k, brand, lay)
                blit(frame, g["_card"], W / 2, H * 0.43 + 40 * (1 - ease_out(e / 0.30)), 1.0, a)

            # captions
            while ci + 1 < len(chunks) and t >= chunks[ci + 1]["start"]:
                ci += 1
            c = chunks[ci]
            # On the stage the headline speaks for itself; captions start with the footage.
            if c["start"] <= t < c["end"] + 0.05 and id(c) not in hidden and t >= (opening if title and short else 0):
                active = max((j for j, w in enumerate(c["words"]) if t >= w["start"] - 0.02), default=0)
                key = (ci, active)
                if key not in cap_cache:
                    cap_cache.clear()
                    cap_cache[key] = caption_image([w["word"] for w in c["words"]], active, brand, lay)
                e = t - c["start"]
                if not (title and not short and t < opening):
                    blit(frame, cap_cache[key], W / 2, H * lay["cap_y"], 0.90 + 0.10 * back_out(e / 0.13) if e < 0.13 else 1.0)

            # subscribe
            if pills and pill_at <= t < pill_at + 2.9:
                e = t - pill_at
                rise = back_out(e / 0.32) if e < 0.32 else 1 - ease_out((e - 2.6) / 0.3) if e > 2.6 else 1
                press = 0.94 if 0.98 <= e < 1.12 else 1.0
                blit(frame, pills[e >= 1.05], W / 2, H * lay["pill_y"] + (1 - rise) * 190, press, min(1, max(rise, 0) * 1.4))

            if not (short and head is not None and t < leave):
                blit(frame, corner, W - (92 if short else 84), H * (0.075 if short else 0.085), 1.0, 0.55)
            enc.stdin.write(frame.tobytes())
    finally:
        enc.stdin.close()
        code = enc.wait()
        Path(wav).unlink(missing_ok=True)
        for c in clips:
            c.cap.release()
    if code:
        raise RuntimeError("ffmpeg could not encode the video")
    return {"opening": "object" if fr else "footage" if title else "none", "hero": hero if fr else None,
            "shots": len(shots), "clips": len(clips), "numbers": [number_text(m, 1) for m in nums], "graphics": len(cards), "seconds": round(total, 2),
            "subscribe_at": round(pill_at, 2) if pill_at is not None else None}
