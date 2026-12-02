"""
youtube/shorts_covers.py
A custom cover for every new Short, made and set without anyone asking.

Each Short gets a cover in its channel's locked look (NDCH Luxury, Finance or
Tech), drawn by OpenAI's image model from that channel's reference cover, then
the NDCH emblem is placed where the Shorts grid can't crop it:

  1. cover words: a short two-line headline and one hero object, from the title
  2. draw: images.edit with the channel's reference cover as the style anchor
  3. judge: a vision model scores the art; below 9.3 (or a misspelling) it is
     redrawn with the judge's notes, up to 3 tries
  4. compose: 1080x1920, art shifted 150 px down so the grid's 2:3 crop keeps
     it whole, the emblem 170 px tall at y=176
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
PASS_SCORE = 9.3
MAX_TRIES = 3
MAX_ROUNDS = 2         # runs a video may fail the bar before it's given up
MAX_SET_FAILS = 6      # non-limit set errors before a finished cover is given up

START = os.environ.get("SHORTS_COVERS_START", "2026-11-30T12:00:00Z")
DAILY_IMAGE_CAP = int(os.environ.get("SHORTS_COVERS_DAILY_IMAGE_CAP", "12"))
MAX_PER_RUN = int(os.environ.get("SHORTS_COVERS_MAX_PER_RUN", "6"))
COST_PER_IMAGE = float(os.environ.get("COVER_COST_PER_IMAGE", "0.20"))
# gpt-image-1 was shut down Oct 23 2026 and gpt-image-1.5 Dec 1 2026; OpenAI's
# deprecations page names the 2.6 pair as their replacement, with 2.5 as fallback.
IMAGE_MODELS = [m.strip() for m in os.environ.get(
    "COVER_IMAGE_MODELS",
    "gpt-image-2.6-sunburst,gpt-image-2.6-flare,gpt-image-2.5-sunburst,gpt-image-2.5-flare",
).split(",") if m.strip()]
JUDGE_MODELS = [m.strip() for m in os.environ.get(
    "COVER_JUDGE_MODELS", "gpt-5,gpt-4.1,gpt-4o").split(",") if m.strip()]

COMMON_RULES = (
    "Vertical 2:3 cover for a YouTube Short. Match the reference image's look exactly: "
    "palette, lighting, type style, layout and finish. Use the new words and hero below, "
    "never the reference's words or object. "
    "The headline is the only text: two lines, spelled exactly as given, all caps, large, "
    "in the upper third, left-aligned, with nothing else written anywhere. "
    "Keep the top 15% of the height in the left 35% of the width completely empty and dark "
    "(a logo goes there later). Keep the bottom 25% dark and free of text and key detail. "
    "The hero is one original, unbranded object: no real brand names, logos, trademarks, "
    "people's faces or watermarks."
)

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
        elif status == "below_bar":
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


def cover_words(client, template: str, title: str, hook: str, topic: str) -> dict[str, str]:
    shots = "\n".join(f'Title: "{t}" -> {{"line1": "{a}", "line2": "{b}", "hero": "{h}"}}'
                      for t, a, b, h in EXAMPLES[template])
    msg = (
        "Write the cover words for a YouTube Short.\n"
        "line1: 1-3 words, all caps. line2: the payoff, 1-3 words, all caps. Together at most 5 words "
        "and 24 characters, plain words a viewer reads in a glance, true to the video, no clickbait lies, "
        "no brand names. hero: one concrete, original object (no brands, no faces) that shows the idea.\n"
        f"Examples for this channel:\n{shots}\n\n"
        f'Title: "{title}"\nHook: "{hook}"\nTopic: "{topic}"\n'
        'Reply as JSON: {"line1": "...", "line2": "...", "hero": "..."}'
    )
    d = _chat_json(client, [{"role": "user", "content": msg}])
    words = {k: str(d.get(k, "")).strip() for k in ("line1", "line2", "hero")}
    if not words["line1"] or not words["line2"] or not words["hero"]:
        raise RuntimeError(f"Cover words incomplete: {d}")
    words["line1"], words["line2"] = words["line1"].upper(), words["line2"].upper()
    return words


def build_prompt(template: str, words: dict[str, str], notes: str = "") -> str:
    p = (f"{COMMON_RULES}\n{STYLES[template]}\n"
         f'Headline line 1: "{words["line1"]}"\nHeadline line 2: "{words["line2"]}"\n'
         f"Hero object: {words['hero']}.")
    if notes:
        p += f"\nFix these problems from the last attempt: {notes}"
    return p


def _fidelity_options(model: str) -> tuple[bool, ...]:
    """input_fidelity is documented for gpt-image-1.5 only; OpenAI says to omit it on gpt-image-2+."""
    return (True, False) if model.startswith("gpt-image-1") else (False,)


def draw(client, template: str, prompt: str) -> bytes:
    ref = ASSETS / f"ref_{template}.jpg"
    last: Exception | None = None
    for model in IMAGE_MODELS:
        for fidelity in _fidelity_options(model):
            try:
                with open(ref, "rb") as f:
                    kw: dict[str, Any] = {"model": model, "image": [f], "prompt": prompt,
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


def score(client, template: str, words: dict[str, str], art: bytes) -> dict[str, Any]:
    ref_b64 = base64.b64encode((ASSETS / f"ref_{template}.jpg").read_bytes()).decode()
    art_b64 = base64.b64encode(_jpeg(art, 1024)).decode()
    msg = (
        "You judge YouTube Shorts covers for a premium channel. Image 1 is the channel's locked "
        "reference look; image 2 is a new cover. Score image 2 from 0 to 10 as a thumbnail a viewer "
        "taps on: same look as the reference, headline legible at phone size, strong single hero, "
        "clean composition, top-left corner empty, bottom quarter dark and clear, nothing cheap or AI-looking. "
        f'The headline must read exactly "{words["line1"]}" / "{words["line2"]}" and there must be no other text. '
        'Reply as JSON: {"score": 0-10 number, "spelled_ok": true|false, "issues": "short fix list"}'
    )
    d = _chat_json(client, [{"role": "user", "content": [
        {"type": "text", "text": msg},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{ref_b64}"}},
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{art_b64}"}},
    ]}], max_tokens=400)
    try:
        s = float(d.get("score", 0))
    except (TypeError, ValueError):
        s = 0.0
    return {"score": s, "spelled_ok": bool(d.get("spelled_ok")), "issues": str(d.get("issues", ""))}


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


def compose(art: bytes):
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


def make_cover(client, item: dict[str, Any]) -> dict[str, Any]:
    """Draw until the bar is met (or tries run out). Returns the log row."""
    words = cover_words(client, item["template"], item["title"], item["hook"], item["topic"])
    best: tuple[float, bytes, dict[str, Any]] | None = None
    notes, images = "", 0
    for attempt in range(1, MAX_TRIES + 1):
        art = draw(client, item["template"], build_prompt(item["template"], words, notes))
        images += 1
        j = score(client, item["template"], words, art)
        print(f"[shorts_covers] {item['video_id']} try {attempt}: {j['score']:.2f} spelled_ok={j['spelled_ok']} {j['issues']}")
        if j["spelled_ok"] and (best is None or j["score"] > best[0]):
            best = (j["score"], art, j)
        if j["spelled_ok"] and j["score"] >= PASS_SCORE:
            break
        notes = j["issues"] or ("the headline is misspelled" if not j["spelled_ok"] else "")
    row = {"video_id": item["video_id"], "template": item["template"],
           "upload_channel": item["upload_channel"], "words": words, "images": images,
           "cost_estimate": round(images * COST_PER_IMAGE, 2)}
    if best is None or best[0] < PASS_SCORE:
        row.update(status="below_bar", score=best[0] if best else None)
        return row
    cover = compose(best[1])
    full = save_jpeg(cover, PENDING_DIR / f"{item['template']}_{item['video_id']}.jpg")
    row.update(score=best[0], preview=_preview(cover, item["template"], item["video_id"]),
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
