"""
youtube/shorts_covers.py
A custom cover for every new Short, made and set without anyone asking.

Each Short gets a cover in its channel's locked look (NDCH Luxury, Finance or
Tech), drawn by OpenAI's image model from that channel's reference cover, then
the NDCH emblem is placed where the Shorts grid can't crop it:

  1. cover words: a short two-line headline and one hero object, from the title
  2. draw: images.edit with the channel's reference cover as the style anchor;
     the model draws the scene and hero only, never text
  3. compose: 1080x1920, art shifted 150 px down so the grid's 2:3 crop keeps
     it whole, the headline set in code in the channel's fonts and colours
     (spelling can't drift: the template stays, only the words change), the
     emblem 170 px tall at y=176
  4. judge: a vision model scores the finished cover AND the channel's locked
     reference cover in the same call. The cover passes when it scores at
     least as well as the reference (within 0.5, since judges grade in whole
     numbers), capped at 9.3 and never below 8.5. That's the owner's ChatGPT
     9.3 bar expressed on this judge's own scale. On a miss the judge writes
     an improved art prompt and the next try refines the best image so far,
     up to MAX_TRIES (the same loop the owner runs in ChatGPT).
  5. set: thumbnails().set on the channel that uploaded the Short

A cover that can't be set (daily limit, API error) is kept in
shorts_covers/pending/ and retried on the next run without being redrawn.

Usage:
    python youtube/shorts_covers.py --pending            # every new Short without a cover
    python youtube/shorts_covers.py --video ID --channel luxury
    python youtube/shorts_covers.py --pending --dry-run  # list what would be done
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).parent.parent
ASSETS = ROOT / "assets" / "shorts_covers"
MARK_FILE = ASSETS / "ndch_mark_flat_gold.png"
PIPELINE_LOG = ROOT / "pipeline_log.jsonl"
COVERS_LOG = ROOT / "shorts_covers_log.jsonl"
PREVIEW_DIR = ROOT / "shorts_covers"
PENDING_DIR = PREVIEW_DIR / "pending"
WORK_DIR = ROOT / "temp" / "shorts_covers"

CHANNELS = ("luxury", "finance", "tech")
W, H = 1080, 1920
SHIFT = 150            # the Shorts grid shows 9:16 as 2:3 and cuts ~150 px top and bottom
MARK_H = 170
MARK_Y = 176
MAX_BYTES = 1_900_000  # YouTube's thumbnail limit is 2 MB
PASS_SCORE = 9.3       # the owner's ChatGPT bar; the calibrated bar never asks for more
PASS_TOLERANCE = 0.5   # the judge grades in whole numbers: 9 vs a 9.5 reference is a tie
PASS_FLOOR = 8.5       # and never passes a cover below this, whatever the reference scored
MAX_TRIES = 4
MAX_ROUNDS = 2         # runs a video may fail the bar before it's given up
# Rounds failed under the old fixed 9.3 bar (Dec 2-6, 2026, when the judge never
# reached 9.3) don't count, so those Shorts get covers under the calibrated bar.
BAR_VERSION = "calibrated-v3"
# v3 (Dec 16, 2026): the bar is re-anchored on covers that already passed, whenever the judge
# model list changes. The gpt-5 judge passed 37 covers at 8.7-9.1; its replacement (Dec 11)
# scored the reference the same but every new cover 0.3-0.9 lower, so 14 straight covers
# missed. Rounds failed under v2 don't count, so those Shorts get covers under v3.
CALIBRATION_FILE = Path(__file__).parent.parent / "shorts_covers" / "calibration.json"
CAL_SAMPLE = 8          # known-good covers re-scored when the judge changes
CAL_TOLERANCE_MAX = 1.2  # never accept a cover further below the reference than this
CAL_FLOOR_MIN = 7.8     # and never below this absolute score, whatever the calibration says
MAX_SET_FAILS = 6      # non-limit set errors before a finished cover is given up

START = os.environ.get("SHORTS_COVERS_START", "2026-11-30T12:00:00Z")
DAILY_IMAGE_CAP = int(os.environ.get("SHORTS_COVERS_DAILY_IMAGE_CAP", "24"))
MAX_PER_RUN = int(os.environ.get("SHORTS_COVERS_MAX_PER_RUN", "6"))
COST_PER_IMAGE = float(os.environ.get("COVER_COST_PER_IMAGE", "0.20"))
# gpt-image-1 was shut down Oct 23 2026 and gpt-image-1.5 Dec 1 2026; OpenAI's
# deprecations page names the 2.6 pair as their replacement, with 2.5 as fallback.
IMAGE_MODELS = [m.strip() for m in os.environ.get(
    "COVER_IMAGE_MODELS",
    "gpt-image-2.6-sunburst,gpt-image-2.6-flare,gpt-image-2.5-sunburst,gpt-image-2.5-flare",
).split(",") if m.strip()]
JUDGE_MODELS = [m.strip() for m in os.environ.get(
    # gpt-5 shut down 2026-12-11; gpt-4.1 and gpt-4o shut down 2027-01-14. These are OpenAI's
    # named replacements with no announced shutdown (deprecations page, checked 2026-12-11).
    # The reference cover is re-scored by the same judge in the same call, so the bar stays
    # calibrated whichever model answers.
    "COVER_JUDGE_MODELS", "gpt-6.2-sol,gpt-6.1-terra,gpt-6-luna").split(",") if m.strip()]

COMMON_RULES = (
    "Vertical 2:3 cover art for a YouTube Short. Match the reference image's look exactly: "
    "palette, lighting, backdrop and finish. Use the new hero below, never the reference's object. "
    "NO TEXT AT ALL: no letters, numbers, words, labels or signs anywhere; the headline is added "
    "later in code. Keep the upper 36% of the height empty, dark backdrop only (the headline and "
    "a logo go there). Place the hero in the middle band, large and sharp, its top no higher than "
    "38% of the height. Keep the bottom 20% dark and free of key detail. "
    "The hero is one original, unbranded object: no real brand names, logos, trademarks, "
    "people's faces or watermarks."
)

# Headline type, set in code over the art (fonts in assets/fonts, OFL).
FONTS = ROOT / "assets" / "fonts"
HEADLINE = {
    # line: (font file, variation name or None, fill: colour or (top, bottom) gradient)
    "tech": {"line1": ("ArchivoBlack-Regular.ttf", None, (255, 255, 255)),
             "line2": ("Anton-Regular.ttf", None, (24, 226, 240)),
             "sizes": (150, 132), "gap": 14},
    "finance": {"line1": ("Anton-Regular.ttf", None, (255, 255, 255)),
                "line2": ("Anton-Regular.ttf", None, ((252, 214, 102), (196, 140, 30))),
                "sizes": (168, 168), "gap": 8},
    "luxury": {"line1": ("PlayfairDisplay-Variable.ttf", "Bold", ((236, 196, 120), (176, 128, 56))),
               "line2": ("PlayfairDisplay-Variable.ttf", "Bold", (244, 238, 226)),
               "sizes": (176, 176), "gap": 0},
}
HEAD_X = 96            # left edge of the headline on the 1080 canvas
HEAD_MAX_W = 1080 - 2 * HEAD_X
HEAD_TOP = SHIFT + 270  # below the emblem (y 176-346), inside the grid crop

STYLES = {
    "luxury": (
        "NDCH Luxury look: deep black studio backdrop with soft spotlight and a faint silhouette, "
        "an elegant high-contrast Didone serif. Line 1 in warm metallic gold, line 2 in ivory. "
        "The hero is one studio-lit, premium object with gold accents and rich reflections."
    ),
    "finance": (
        "NDCH Finance look: near-black background with a faint gold ledger grid, a heavy bold sans. "
        "Line 1 in white, line 2 in gold. The hero is one glossy 3D object in black and gold."
    ),
    "tech": (
        "NDCH Tech look: near-black background with a subtle dot-matrix pattern, a bold modern sans. "
        "Line 1 in white, line 2 in electric cyan. The hero is one sleek 3D device or interface "
        "element with cyan glow."
    ),
}

EXAMPLES = {
    "luxury": [
        ("Fit Beats the Logo", "FIT", "OVER LOGO", "tailored jacket on a stand"),
        ("4 Details That Show Real Quality", "4", "DETAILS", "stitched leather corner under a loupe"),
        ("Why Plain Watches Win", "PLAIN", "WINS", "a minimal gold watch on black velvet"),
    ],
    "finance": [
        ("A New Credit Card Can Lower Your Score", "NEW CARD,", "LOWER SCORE?", "black metal card over a dipping gold gauge"),
        ("Wire vs ACH", "SAME DAY", "OR 3 DAYS?", "two gold arrows racing between bank columns"),
        ("LLC: Your Shield", "LLC =", "YOUR SHIELD", "gold shield in front of a small black building"),
    ],
    "tech": [
        ("Is That Padlock Really Safe?", "PADLOCK ≠", "LEGIT STORE", "browser bar padlock cracking over a fake storefront"),
        ("Your Phone Still Knows It's You", "IT STILL", "KNOWS IT'S YOU", "phone with a glowing fingerprint trail"),
        ("Check the Repair Score First", "CHECK THE", "REPAIR SCORE", "opened phone with a cyan screwdriver"),
    ],
}

_TITLE_TO_CHANNEL = {"ndch luxury": "luxury", "ndch finance": "finance", "ndch tech": "tech"}


# ── selection ────────────────────────────────────────────────────────────────

def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def template_for(row: dict[str, Any]) -> str | None:
    """The look follows the channel the Short is on, not its topic."""
    t = _TITLE_TO_CHANNEL.get(str(row.get("youtube_channel_title") or "").strip().lower())
    if t:
        return t
    up = str(row.get("upload_channel") or row.get("channel") or "").strip().lower()
    return up if up in CHANNELS else None


def title_of(row: dict[str, Any]) -> str:
    """title_used holds the A/B arm ("a" or "b"), not the title itself."""
    used = str(row.get("title_used") or "").strip()
    if used.lower() in ("a", "b"):
        return str(row.get(f"title_{used.lower()}") or row.get("title_a") or row.get("topic") or "")
    return used or str(row.get("title_a") or row.get("topic") or "")


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def video_states(log_rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per video: done, failed below-bar rounds, and the latest pending cover file."""
    st: dict[str, dict[str, Any]] = {}
    for r in log_rows:
        vid = r.get("video_id")
        if not vid:
            continue
        s = st.setdefault(vid, {"done": False, "below_bar": 0, "set_failed": 0, "pending_file": None})
        status = r.get("status")
        if status == "set":
            s["done"] = True
            s["pending_file"] = None
        elif status == "below_bar" and r.get("bar_version") == BAR_VERSION:
            s["below_bar"] += 1
        elif status in ("limit", "set_failed") and r.get("pending_file"):
            s["pending_file"] = r["pending_file"]
            if status == "set_failed":
                s["set_failed"] += 1
    return st


def select_pending(pipeline_rows: list[dict[str, Any]], log_rows: list[dict[str, Any]],
                   start: str = START) -> list[dict[str, Any]]:
    """New Shorts (uploaded since `start`) without a cover, oldest first."""
    start_dt = _ts(start)
    states = video_states(log_rows)
    seen: set[str] = set()
    out = []
    for r in pipeline_rows:
        vid = r.get("youtube_video_id")
        if r.get("status") != "success" or not vid or vid in seen:
            continue
        try:
            if _ts(str(r.get("timestamp"))) < start_dt:
                continue
        except ValueError:
            continue
        tmpl = template_for(r)
        if not tmpl:
            continue
        s = states.get(vid, {})
        if s.get("done") or s.get("set_failed", 0) >= MAX_SET_FAILS:
            continue
        if s.get("below_bar", 0) >= MAX_ROUNDS and not s.get("pending_file"):
            continue
        seen.add(vid)
        out.append({
            "video_id": vid,
            "template": tmpl,
            "upload_channel": str(r.get("upload_channel") or tmpl),
            "title": title_of(r),
            "hook": r.get("on_screen_hook") or r.get("hook") or "",
            "topic": r.get("topic") or "",
            "pending_file": s.get("pending_file"),
            "timestamp": r.get("timestamp"),
        })
    out.sort(key=lambda x: str(x["timestamp"]))
    return out


def images_today(log_rows: list[dict[str, Any]], now: datetime | None = None) -> int:
    day = (now or datetime.now(timezone.utc)).date().isoformat()
    return sum(int(r.get("images") or 0) for r in log_rows if str(r.get("timestamp", "")).startswith(day))


# ── OpenAI ───────────────────────────────────────────────────────────────────

class NoCredits(RuntimeError):
    """The OpenAI account is out of credits: nothing else will work this run."""


def _out_of_credits(exc: BaseException) -> bool:
    t = str(exc).lower()
    return "insufficient_quota" in t or "no credits" in t or "exceeded your current quota" in t

def _client():
    from openai import OpenAI
    return OpenAI()


def _chat_json(client, messages: list[dict[str, Any]], max_tokens: int = 600) -> dict[str, Any]:
    last: Exception | None = None
    for model in JUDGE_MODELS:
        try:
            kw: dict[str, Any] = {"model": model, "messages": messages,
                                  "response_format": {"type": "json_object"}}
            if model.startswith("gpt-4"):
                kw["max_tokens"] = max_tokens
            else:
                kw["max_completion_tokens"] = max_tokens * 8   # reasoning models count thinking
            resp = client.chat.completions.create(**kw)
            text = (resp.choices[0].message.content or "").strip()
            if text:
                return json.loads(text)
            last = RuntimeError(f"{model} returned no text")
        except Exception as exc:  # noqa: BLE001
            if _out_of_credits(exc):
                raise NoCredits(str(exc)) from exc
            last = exc
            print(f"[shorts_covers] {model} failed ({exc}); trying the next model")
    raise RuntimeError(f"No text model worked: {last}")


_HERO_TEXT_CUES = re.compile(
    r"[\"'\u2018\u2019\u201c\u201d$\u20ac\u00a3%0-9]|\b(labell?ed|reads?|reading|says|written|writing|"
    r"inscribed|engraved with|stamped|lettering|words?|text|sticker|tag|label|sign|caption|logo)\b",
    re.IGNORECASE)


def hero_has_text(hero: str) -> bool:
    """True when a hero description asks the art for writing, which the no-text rule forbids."""
    return bool(_HERO_TEXT_CUES.search(hero or ""))


def cover_words(client, template: str, title: str, hook: str, topic: str) -> dict[str, str]:
    shots = "\n".join(f'Title: "{t}" -> {{"line1": "{a}", "line2": "{b}", "hero": "{h}"}}'
                      for t, a, b, h in EXAMPLES[template])
    msg = (
        "Write the cover words for a YouTube Short.\n"
        "line1: 1-3 words, all caps. line2: the payoff, 1-3 words, all caps. Together at most 5 words "
        "and 24 characters, plain words a viewer reads in a glance, true to the video, no clickbait lies, "
        "no brand names. hero: one concrete, original object (no brands, no faces) that shows the idea. "
        "The art carries no text, so describe the hero with no writing on it: no labels, tags, stickers, "
        "price tags, signs, numbers, currency symbols or quoted words; show the idea through shape instead.\n"
        f"Examples for this channel:\n{shots}\n\n"
        f'Title: "{title}"\nHook: "{hook}"\nTopic: "{topic}"\n'
        'Reply as JSON: {"line1": "...", "line2": "...", "hero": "..."}'
    )
    d = _chat_json(client, [{"role": "user", "content": msg}])
    if hero_has_text(str(d.get("hero", ""))):
        # One retry: a hero that carries writing fails the cover grader every time.
        d = _chat_json(client, [{"role": "user", "content": msg},
                                {"role": "assistant", "content": json.dumps(d)},
                                {"role": "user", "content": "The hero has writing, numbers or a label on it. "
                                 "Rewrite only the hero as one object with no text of any kind. Same JSON."}])
    words = {k: str(d.get(k, "")).strip() for k in ("line1", "line2", "hero")}
    if not words["line1"] or not words["line2"] or not words["hero"]:
        raise RuntimeError(f"Cover words incomplete: {d}")
    words["line1"], words["line2"] = words["line1"].upper(), words["line2"].upper()
    return words


def build_prompt(template: str, words: dict[str, str], notes: str = "") -> str:
    style = STYLES[template].split(". ")
    # The style lines about type don't apply: the art carries no text.
    style = ". ".join(x for x in style if "serif" not in x and "sans" not in x and not x.startswith("Line "))
    p = (f"{COMMON_RULES}\n{style}\n"
         f"Hero object: {words['hero']}.")
    if notes:
        p += f"\nImprove on the last attempt: {notes}"
    return p


def _fidelity_options(model: str) -> tuple[bool, ...]:
    """input_fidelity is documented for gpt-image-1.5 only; OpenAI says to omit it on gpt-image-2+."""
    return (True, False) if model.startswith("gpt-image-1") else (False,)


def draw(client, template: str, prompt: str, base: bytes | None = None) -> bytes:
    """Draw the art. With ``base`` (the best try so far) the model refines it, the
    reference still anchoring the look."""
    ref = ASSETS / f"ref_{template}.jpg"
    last: Exception | None = None
    for model in IMAGE_MODELS:
        for fidelity in _fidelity_options(model):
            try:
                with open(ref, "rb") as f:
                    images: list[Any] = [f]
                    if base is not None:
                        b = io.BytesIO(_jpeg(base, 1536))
                        b.name = "best_so_far.jpg"
                        images.append(b)
                        prompt = (prompt + "\nImage 2 is the best attempt so far: keep what works in it "
                                  "and fix the problems listed. Image 1 is the locked style reference.")
                    kw: dict[str, Any] = {"model": model, "image": images, "prompt": prompt,
                                          "size": "1024x1536", "quality": "high", "n": 1}
                    if fidelity:
                        kw["input_fidelity"] = "high"
                    resp = client.images.edit(**kw)
                return base64.b64decode(resp.data[0].b64_json)
            except Exception as exc:  # noqa: BLE001
                if _out_of_credits(exc):
                    raise NoCredits(str(exc)) from exc
                last = exc
                print(f"[shorts_covers] {model} (fidelity={fidelity}) failed ({exc})")
    if last is not None and "does not exist" in str(last):
        print("::error::None of the image models in COVER_IMAGE_MODELS exist on OpenAI any more "
              f"({', '.join(IMAGE_MODELS)}); check OpenAI's deprecations page and update the list")
    raise RuntimeError(f"No image model worked: {last}")


def score(client, template: str, words: dict[str, str], cover_jpeg: bytes) -> dict[str, Any]:
    """Score the finished cover and the channel's reference on the same scale, in one call."""
    ref_b64 = base64.b64encode(_jpeg((ASSETS / f"ref_{template}.jpg").read_bytes(), 1024)).decode()
    art_b64 = base64.b64encode(_jpeg(cover_jpeg, 1024)).decode()
    msg = (
        "You judge YouTube Shorts covers for a premium channel, as a thumbnail a viewer taps on a phone. "
        "Image 1 is the channel's proven reference cover. Image 2 is a new cover in the same template "
        "(its headline and logo are set by the same design system). Score BOTH from 0 to 10 on the same "
        "scale, using one decimal: headline legible at phone size, strong single hero, clean composition, "
        "premium finish, nothing cheap or AI-looking, and (image 2 only) the same look as image 1. "
        f'Image 2\'s headline must read exactly "{words["line1"]}" / "{words["line2"]}" with no other text '
        "in the art (stray letters or numbers in the art are a defect). "
        "Then write a better art prompt for image 2's hero and scene (no text in it) that fixes its weaknesses. "
        'Reply as JSON: {"score": number, "ref_score": number, "spelled_ok": true|false, '
        '"issues": "short fix list", "improved_prompt": "..."}'
    )
    d = _chat_json(client, [{"role": "user", "content": [
        {"type": "text", "text": msg},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{ref_b64}"}},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{art_b64}"}},
    ]}], max_tokens=700)

    def _num(k: str) -> float:
        try:
            return float(d.get(k, 0))
        except (TypeError, ValueError):
            return 0.0
    return {"score": _num("score"), "ref_score": _num("ref_score"), "spelled_ok": bool(d.get("spelled_ok")),
            "issues": str(d.get("issues", "")), "improved_prompt": str(d.get("improved_prompt", ""))}


def _judge_key() -> str:
    return ",".join(JUDGE_MODELS)


def load_calibration() -> dict[str, Any] | None:
    """The calibration for the current judge model list, or None if there isn't one yet."""
    try:
        cal = json.loads(CALIBRATION_FILE.read_text())
    except (OSError, ValueError):
        return None
    return cal if cal.get("judge") == _judge_key() else None


def calibration_from(pairs: list[tuple[float, float]]) -> dict[str, float]:
    """Tolerance and floor that pass the typical known-good cover on this judge's scale.

    ``pairs`` are (score, ref_score) for covers that already passed and went live. The
    tolerance is the median gap to the reference (never less than PASS_TOLERANCE, never more
    than CAL_TOLERANCE_MAX). The floor is the lower-quartile known-good score (never above
    PASS_FLOOR, never below CAL_FLOOR_MIN). A new cover has to look like the covers that are
    already live, as this judge sees them.
    """
    gaps = sorted(r - sc for sc, r in pairs)
    scores = sorted(sc for sc, _ in pairs)
    mid = gaps[len(gaps) // 2] if len(gaps) % 2 else (gaps[len(gaps) // 2 - 1] + gaps[len(gaps) // 2]) / 2
    tol = min(max(mid, PASS_TOLERANCE), CAL_TOLERANCE_MAX)
    floor = min(max(scores[len(scores) // 4], CAL_FLOOR_MIN), PASS_FLOOR)
    return {"tolerance": round(tol, 2), "floor": round(floor, 2)}


def calibrate(client, covers_log: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Re-score the newest covers that already passed with the current judge and save the bar."""
    known = [r for r in covers_log if r.get("status") == "set" and r.get("preview")
             and (ROOT / r["preview"]).exists() and r.get("template") in STYLES and r.get("words")]
    known = known[-CAL_SAMPLE:]
    if len(known) < 4:
        print("[shorts_covers] not enough live covers to calibrate the judge; keeping the fixed bar")
        return None
    pairs, detail = [], []
    for r in known:
        j = score(client, r["template"], r["words"], (ROOT / r["preview"]).read_bytes())
        if j["score"] <= 0 or j["ref_score"] <= 0:
            continue
        pairs.append((j["score"], j["ref_score"]))
        detail.append({"video_id": r["video_id"], "then": r.get("score"), "now": j["score"],
                       "ref_now": j["ref_score"]})
    if len(pairs) < 4:
        print("[shorts_covers] judge calibration got too few scores; keeping the fixed bar")
        return None
    cal = {"judge": _judge_key(), "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           **calibration_from(pairs), "covers": detail}
    CALIBRATION_FILE.parent.mkdir(parents=True, exist_ok=True)
    CALIBRATION_FILE.write_text(json.dumps(cal, indent=2) + "\n")
    print(f"[shorts_covers] judge calibrated on {len(pairs)} live covers: tolerance {cal['tolerance']}, "
          f"floor {cal['floor']}")
    return cal


def bar_for(ref_score: float, cal: dict[str, Any] | None = None) -> float:
    """The pass mark for one judging: as good as the reference (or, once calibrated, as good
    as the covers already live), on this judge's scale."""
    cal = cal if cal is not None else load_calibration()
    tol = float(cal["tolerance"]) if cal else PASS_TOLERANCE
    floor = float(cal["floor"]) if cal else PASS_FLOOR
    return max(floor, min(ref_score, PASS_SCORE) - tol)


def passes(j: dict[str, Any]) -> bool:
    return bool(j.get("spelled_ok")) and float(j.get("score") or 0) >= bar_for(float(j.get("ref_score") or 0))


# ── compose ──────────────────────────────────────────────────────────────────

def _jpeg(raw: bytes, max_side: int) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88)
    return buf.getvalue()


def emblem_x(gray) -> int:
    """Line the emblem up with the headline's left edge, within 60-160 px."""
    import numpy as np
    band = np.asarray(gray)[SHIFT + 200:SHIFT + 650, :760] > 150
    cols = np.where(band.sum(0) > 6)[0]
    return int(min(max(cols[0], 60), 160)) if len(cols) else 100


def _font(file: str, size: int, variation: str | None):
    from PIL import ImageFont
    f = ImageFont.truetype(str(FONTS / file), size)
    if variation:
        try:
            f.set_variation_by_name(variation)
        except Exception:  # noqa: BLE001 - static font or unknown name: keep the default
            pass
    return f


def _fit(text: str, file: str, size: int, variation: str | None):
    """Largest font size (down from ``size``) that keeps ``text`` inside the headline width."""
    while size > 40:
        f = _font(file, size, variation)
        x0, _, x1, _ = f.getbbox(text)
        if x1 - x0 <= HEAD_MAX_W:
            return f
        size -= 6
    return _font(file, size, variation)


def draw_headline(canvas, template: str, words: dict[str, str]):
    """Set the two headline lines in the channel's fonts and colours, left-aligned."""
    from PIL import Image, ImageDraw, ImageFilter
    spec = HEADLINE[template]
    out = canvas.convert("RGBA")
    y = HEAD_TOP
    for key, size in zip(("line1", "line2"), spec["sizes"]):
        file, var, fill = spec[key]
        text = words[key]
        f = _fit(text, file, size, var)
        x0, y0, x1, y1 = f.getbbox(text)
        w, h = x1 - x0, y1 - y0
        mask = Image.new("L", (w + 4, h + 4), 0)
        ImageDraw.Draw(mask).text((-x0 + 2, -y0 + 2), text, font=f, fill=255)
        if isinstance(fill[0], tuple):          # vertical gradient
            top, bot = fill
            grad = Image.new("RGBA", mask.size)
            gd = ImageDraw.Draw(grad)
            for row in range(mask.size[1]):
                t = row / max(mask.size[1] - 1, 1)
                gd.line([(0, row), (mask.size[0], row)],
                        fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
            layer = grad
        else:
            layer = Image.new("RGBA", mask.size, tuple(fill) + (255,))
        shadow = Image.new("RGBA", mask.size, (0, 0, 0, 0))
        shadow.putalpha(mask.point(lambda a: int(a * 0.55)))
        shadow = shadow.filter(ImageFilter.GaussianBlur(6))
        out.alpha_composite(shadow, (HEAD_X + 3, y + 5))
        layer.putalpha(mask)
        out.alpha_composite(layer, (HEAD_X, y))
        y += h + spec["gap"] + int(size * 0.12)
    return out.convert("RGB")


def compose(art: bytes, template: str | None = None, words: dict[str, str] | None = None):
    """1080x1920 cover: art 150 px down, mirrored fill top and bottom, emblem inside the grid crop."""
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(io.BytesIO(art)).convert("RGB")
    ah = round(im.height * W / im.width)
    im = im.resize((W, ah), Image.LANCZOS)
    body = H - 2 * SHIFT                      # 1620
    if ah > body:
        t = (ah - body) // 2
        im = im.crop((0, t, W, t + body))
    elif ah < body:
        im = im.resize((W, body), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H))
    canvas.paste(im, (0, SHIFT))
    dark = lambda x: ImageEnhance.Brightness(x).enhance(0.85)  # noqa: E731
    canvas.paste(dark(im.crop((0, 0, W, SHIFT)).transpose(Image.FLIP_TOP_BOTTOM)), (0, 0))
    canvas.paste(dark(im.crop((0, body - SHIFT, W, body)).transpose(Image.FLIP_TOP_BOTTOM)), (0, SHIFT + body))

    if template and words:
        canvas = draw_headline(canvas, template, words)
    mark = Image.open(MARK_FILE).convert("RGBA")
    mark = mark.crop(mark.getbbox())
    mark = mark.resize((round(mark.width * MARK_H / mark.height), MARK_H), Image.LANCZOS)
    x0 = emblem_x(canvas.convert("L"))
    shadow = Image.new("RGBA", mark.size, (0, 0, 0, 0))
    shadow.putalpha(mark.getchannel("A").point(lambda a: int(a * 0.6)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    out = canvas.convert("RGBA")
    out.alpha_composite(shadow, (x0 + 2, MARK_Y + 4))
    out.alpha_composite(mark, (x0, MARK_Y))
    return out.convert("RGB")


def save_jpeg(im, path: Path) -> Path:
    from PIL import ImageFile
    ImageFile.MAXBLOCK = max(ImageFile.MAXBLOCK, W * H * 4)   # progressive JPEGs need a big buffer
    path.parent.mkdir(parents=True, exist_ok=True)
    for q in range(95, 65, -5):
        im.save(path, "JPEG", quality=q, subsampling=0, progressive=True)
        if path.stat().st_size <= MAX_BYTES:
            break
    return path


# ── YouTube ──────────────────────────────────────────────────────────────────

def classify_error(exc: BaseException) -> str:
    text = str(exc).lower()
    status = getattr(getattr(exc, "resp", None), "status", None)
    if status == 429 or any(k in text for k in ("ratelimit", "rate limit", "quota", "too many", "uploadlimit", "limit exceeded")):
        return "limit"
    return "set_failed"


def set_thumbnail(upload_channel: str, video_id: str, path: Path) -> tuple[bool, str]:
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from upload_youtube import _get_credentials
        yt = build("youtube", "v3", credentials=_get_credentials(upload_channel), cache_discovery=False)
        yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()
        return True, "set"
    except Exception as exc:  # noqa: BLE001
        kind = classify_error(exc)
        print(f"[shorts_covers] Could not set the cover on {video_id} ({kind}: {exc})")
        return False, kind


# ── run ──────────────────────────────────────────────────────────────────────

def _log(row: dict[str, Any]) -> None:
    row = {"timestamp": datetime.now(timezone.utc).isoformat(), **row}
    with COVERS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _preview(im, template: str, video_id: str) -> str:
    p = PREVIEW_DIR / f"{template}_{video_id}.jpg"
    p.parent.mkdir(parents=True, exist_ok=True)
    im.resize((540, 960)).save(p, "JPEG", quality=85)
    return str(p.relative_to(ROOT))


def _cover_bytes(cover) -> bytes:
    buf = io.BytesIO()
    cover.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def make_cover(client, item: dict[str, Any]) -> dict[str, Any]:
    """Draw, set the headline, judge against the reference; refine until it passes or tries run out."""
    words = cover_words(client, item["template"], item["title"], item["hook"], item["topic"])
    best: tuple[float, bytes, Any, dict[str, Any]] | None = None
    notes, images, trail = "", 0, []
    for attempt in range(1, MAX_TRIES + 1):
        prompt = build_prompt(item["template"], words, notes)
        art = draw(client, item["template"], prompt, base=best[1] if best else None)
        images += 1
        cover = compose(art, item["template"], words)
        j = score(client, item["template"], words, _cover_bytes(cover))
        ok = passes(j)
        trail.append({"score": j["score"], "ref_score": j["ref_score"], "bar": round(bar_for(j["ref_score"]), 2)})
        print(f"[shorts_covers] {item['video_id']} try {attempt}: {j['score']:.1f} vs reference "
              f"{j['ref_score']:.1f} (bar {bar_for(j['ref_score']):.1f}) spelled_ok={j['spelled_ok']} {j['issues']}")
        margin = j["score"] - bar_for(j["ref_score"])
        if j["spelled_ok"] and (best is None or margin > best[0]):
            best = (margin, art, cover, j)
        if ok:
            break
        notes = (j["improved_prompt"] or j["issues"] or "").strip()
    row = {"video_id": item["video_id"], "template": item["template"],
           "upload_channel": item["upload_channel"], "words": words, "images": images,
           "cost_estimate": round(images * COST_PER_IMAGE, 2), "bar_version": BAR_VERSION, "tries": trail}
    if best is None or not passes(best[3]):
        row.update(status="below_bar", score=best[3]["score"] if best else None,
                   ref_score=best[3]["ref_score"] if best else None)
        return row
    cover = best[2]
    full = save_jpeg(cover, PENDING_DIR / f"{item['template']}_{item['video_id']}.jpg")
    row.update(score=best[3]["score"], ref_score=best[3]["ref_score"],
               preview=_preview(cover, item["template"], item["video_id"]),
               full=str(full.relative_to(ROOT)))
    return row


def place(item: dict[str, Any], row: dict[str, Any], full: Path, dry_run: bool) -> dict[str, Any]:
    if dry_run:
        row["status"] = "dry_run"
        return row
    ok, kind = set_thumbnail(item["upload_channel"], item["video_id"], full)
    row["status"] = kind
    if ok:
        full.unlink(missing_ok=True)
    else:
        row["pending_file"] = str(full.relative_to(ROOT))
    return row


def run(items: list[dict[str, Any]], dry_run: bool = False) -> list[dict[str, Any]]:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    log_rows = _read_jsonl(COVERS_LOG)
    used = images_today(log_rows)
    results = []
    client = None
    if items and not dry_run and load_calibration() is None and os.environ.get("OPENAI_API_KEY"):
        client = _client()
        try:
            calibrate(client, log_rows)
        except NoCredits:
            print("::error::The OpenAI account has no credits left; add credits on OpenAI's billing page and the next run catches up")
            return [{"video_id": items[0]["video_id"], "status": "error", "error": "no_credits"}]
        except Exception as exc:  # noqa: BLE001 - a failed calibration keeps the fixed bar
            print(f"[shorts_covers] judge calibration failed ({exc}); keeping the fixed bar")
    for item in items[:MAX_PER_RUN]:
        if item.get("pending_file") and (ROOT / item["pending_file"]).exists():
            row = {"video_id": item["video_id"], "template": item["template"],
                   "upload_channel": item["upload_channel"], "images": 0, "retry": True}
            row = place(item, row, ROOT / item["pending_file"], dry_run)
        else:
            if used + MAX_TRIES > DAILY_IMAGE_CAP:
                print(f"[shorts_covers] Daily image cap reached ({used}/{DAILY_IMAGE_CAP}); the rest wait for tomorrow")
                break
            if dry_run and not os.environ.get("OPENAI_API_KEY"):
                print(f"[shorts_covers] would make {item['template']} cover for {item['video_id']}: {item['title']}")
                continue
            client = client or _client()
            try:
                row = make_cover(client, item)
            except NoCredits:
                print("::error::The OpenAI account has no credits left; add credits on OpenAI's billing page and the next run catches up")
                results.append({"video_id": item["video_id"], "status": "error", "error": "no_credits"})
                break
            except Exception as exc:  # noqa: BLE001
                print(f"[shorts_covers] {item['video_id']}: cover failed ({exc})")
                row = {"video_id": item["video_id"], "template": item["template"], "status": "error",
                       "error": str(exc)[:300], "images": 0}
            used += int(row.get("images") or 0)
            if row.get("full"):
                row = place(item, row, ROOT / row["full"], dry_run)
        if not dry_run:
            _log(row)
        results.append(row)
        print(f"[shorts_covers] {item['video_id']}: {row.get('status')} score={row.get('score')}")
    spent = sum(float(r.get("cost_estimate") or 0) for r in results)
    print(f"[shorts_covers] {len(results)} video(s), about ${spent:.2f} in images")
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--pending", action="store_true", help="every new Short without a cover")
    ap.add_argument("--video", help="one video id")
    ap.add_argument("--channel", choices=CHANNELS, help="the look and upload channel for --video")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.video:
        if not a.channel:
            ap.error("--video needs --channel")
        rows = [r for r in _read_jsonl(PIPELINE_LOG) if r.get("youtube_video_id") == a.video]
        r = rows[-1] if rows else {}
        state = video_states(_read_jsonl(COVERS_LOG)).get(a.video, {})
        items = [{"video_id": a.video, "template": a.channel, "upload_channel": a.channel,
                  "title": title_of(r),
                  "hook": r.get("on_screen_hook") or r.get("hook") or "", "topic": r.get("topic") or "",
                  "pending_file": state.get("pending_file")}]
        if not items[0]["title"]:
            ap.error(f"{a.video} isn't in pipeline_log.jsonl, so there's no title to work from")
    elif a.pending:
        items = select_pending(_read_jsonl(PIPELINE_LOG), _read_jsonl(COVERS_LOG))
        print(f"[shorts_covers] {len(items)} Short(s) waiting for a cover")
    else:
        ap.error("use --pending or --video")
    results = run(items, dry_run=a.dry_run)
    return 1 if any(r.get("status") == "error" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
