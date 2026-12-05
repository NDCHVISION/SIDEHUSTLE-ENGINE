"""
youtube/longform_teaser.py
A 30 to 45 second Short for each long-form, on the long-form's own channel,
that sends viewers to the full video.

Each teaser is written by hand in youtube/longform_teasers/<long_form_id>.json
(facts taken from the long-form's own script) and built with the same parts as
the daily Shorts: the channel voice, portrait stock footage, the music bed,
timed captions, the hook card from frame one, the NDCH watermark, then
final_qa (-14 LUFS, true peak at or under -1 dBTP) and the polish gate.

Two steps, run separately so the file that goes public is the file that was
reviewed:

  render   builds each teaser and writes the video under a descriptive name
           from its title (what-a-private-jet-flight-really-costs.mp4, never
           <id>.mp4), plus <id>.qc.json, a contact sheet and the first frame,
           to --out. Nothing is uploaded.
  upload   takes the reviewed files, checks them again, and uploads each one
           PRIVATE with publishAt set (YouTube makes it public at that time).
           It refuses a teaser that would go public before its long-form, a
           publish time in the past, or a file that failed any check, and it
           only runs with --confirm PUBLISH. Each upload is logged to
           pipeline_log.jsonl (kind=longform_teaser) so the schedule page, the
           repeat check and the NDCH cover job pick it up.

The related video (the link to the long-form under the Short) is set in
YouTube Studio after upload; the Data API has no field for it.

Usage:
    python youtube/longform_teaser.py validate
    python youtube/longform_teaser.py render --ids gxc8Ukp4vxo,MhBrhAjHpXg --out out
    python youtube/longform_teaser.py upload --ids gxc8Ukp4vxo --from-dir dl --confirm PUBLISH
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).parent.parent
TEASER_DIR = Path(__file__).parent / "longform_teasers"
RELEASES_DOC = ROOT / "docs" / "longform_releases.md"
PIPELINE_LOG = ROOT / "pipeline_log.jsonl"
CT = ZoneInfo("America/Chicago")
KIND = "longform_teaser"

CHANNELS = ("finance", "tech", "luxury")
CHANNEL_TAG = {"finance": "#NDCHFinance", "tech": "#NDCHTech", "luxury": "#NDCHLuxury"}
CLOSING_LINE = "The full breakdown is linked on this Short."
WORDS = (80, 120)                 # 120 is the polish gate's Short limit
# Characters per second of each channel voice, measured on the first teaser renders
# (run 47229661601: finance 441 ch in 24.3 s, luxury 476 in 30.4 s, tech 491 in 32.0 s).
SPEECH_CPS = {"finance": 18.1, "luxury": 15.7, "tech": 15.3}
EST_SECONDS = (31.5, 44.0)        # estimated read time a script must land in (margin inside SECONDS)
SECONDS = (29.5, 46.0)            # a teaser outside this is held
LUFS_RANGE = (-15.0, -13.0)       # final_qa normalises to -14
TRUE_PEAK_MAX = -1.0
MIN_GAP_AFTER_LONGFORM = timedelta(hours=1)
FOOTAGE_CLIPS = 8
RECENT_FOOTAGE_VIDEOS = 40        # same rule as the daily Shorts

REQUIRED = ("long_form_video_id", "channel", "long_form_title", "long_form_public_ct",
            "publish_at_ct", "topic", "title", "on_screen_hook", "script",
            "description", "tags", "broll_queries")

# House copy rules (owner's standing preferences).
BANNED_PHRASES = ("noise", "the work")
DASHES = ("—", "–")     # em and en dash
HEARTS = ("❤", "♥", "\U0001F493", "\U0001F495", "\U0001F496", "\U0001F497",
          "\U0001F498", "\U0001F499", "\U0001F49A", "\U0001F49B", "\U0001F49C", "\U0001F49D",
          "\U0001F49E", "\U0001F5A4", "\U0001F90D", "\U0001F90E", "\U0001F9E1", "❣",
          "\U0001F60D", "\U0001F970", "\U0001FA77", "\U0001FA75", "\U0001FA76")
# No promises about how often videos come out.
CADENCE = re.compile(
    r"\b(every (day|week|month|morning|night|monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b"
    r"|\b(daily|weekly) (videos?|shorts?|uploads?)\b|\bnew (videos?|shorts?) (every|each)\b"
    r"|\bsubscribe for more\b|\bnext week\b|\bcoming (soon|tomorrow)\b", re.I)


# ---------------------------------------------------------------------------
# Teaser files
# ---------------------------------------------------------------------------

def load(video_id: str, folder: Path = TEASER_DIR) -> dict[str, Any]:
    return json.loads((folder / f"{video_id}.json").read_text(encoding="utf-8"))


def load_all(folder: Path = TEASER_DIR) -> list[dict[str, Any]]:
    return sorted((json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*.json")),
                  key=lambda t: (t.get("publish_at_ct", ""), t.get("channel", "")))


def parse_ct(value: str) -> datetime:
    """'2026-12-04 13:00' (Central) -> aware datetime."""
    return datetime.strptime(value.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=CT)


def publish_at_utc(teaser: dict[str, Any]) -> str:
    return parse_ct(teaser["publish_at_ct"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hashtags(description: str) -> list[str]:
    last = description.strip().splitlines()[-1] if description.strip() else ""
    return re.findall(r"#\w+", last)


def copy_problems(field: str, text: str) -> list[str]:
    out = []
    for phrase in BANNED_PHRASES:
        if re.search(rf"\b{re.escape(phrase)}\b", text, re.I):
            out.append(f"{field}: uses the banned phrase {phrase!r}")
    if any(d in text for d in DASHES):
        out.append(f"{field}: has an em or en dash")
    if any(h in text for h in HEARTS):
        out.append(f"{field}: has a heart emoji (use 💪)")
    if CADENCE.search(text):
        out.append(f"{field}: promises how often videos come out")
    return out


def estimated_seconds(teaser: dict[str, Any]) -> float | None:
    """How long the channel voice takes to read the script, from measured renders."""
    cps = SPEECH_CPS.get(teaser.get("channel", ""))
    return len(teaser.get("script", "")) / cps if cps else None


# Stock clips whose page names a person are left out: the on-screen rule (people are
# brown-skinned or racially ambiguous) can't be read from a search result, and the first
# renders picked white faces. Hands and objects carry these Shorts instead.
PEOPLE_WORDS = re.compile(
    r"\b(?:man|men|woman|women|guy|guys|girl|girls|boy|boys|person|persons|people|face|faces|"
    r"portrait|father|mother|dad|mom|daughter|son|couple|businessman|businesswoman|lady|ladies|"
    r"gentleman|child|children|kid|kids|family|friends|gamer|eye|eyes|model|selfie|teenager|"
    r"student|crowd)\b")


def clip_words(clip: dict[str, Any]) -> str:
    """The words a stock site gives a clip: its page slug (minus the id) and any tags."""
    slug = str(clip.get("page_url", "")).rstrip("/").rsplit("/", 1)[-1]
    slug = re.sub(r"-?\d+$", "", slug).replace("-", " ").replace("_", " ")
    return f"{slug} {clip.get('tags', '')}".lower()


def footage_filter(teaser: dict[str, Any]):
    """Reason to skip a stock clip for this teaser, or None to take it."""
    must = [w.lower() for w in teaser.get("footage_must") or []]
    avoid = [w.lower() for w in teaser.get("footage_avoid") or []]

    def reason(clip: dict[str, Any]) -> str | None:
        words = clip_words(clip)
        if PEOPLE_WORDS.search(words):
            return "shows a person"
        for w in avoid:
            if re.search(rf"\b{re.escape(w)}\b", words):
                return f"off-topic ({w})"
        if must and not any(re.search(rf"\b{re.escape(w)}\b", words) for w in must):
            return "not on this teaser's subject"
        return None
    return reason


def skipped_clip_ids(teaser: dict[str, Any]) -> set[str]:
    """Clips turned down by eye after a render (e.g. fair-skinned hands), so a re-render
    can't pick them again. Ids as the stock site gives them: "pexels:6278834"."""
    return {str(i).lower() for i in teaser.get("footage_skip_ids") or []}


def validate(teaser: dict[str, Any]) -> list[str]:
    """Everything that would make this teaser wrong before a single render."""
    from yt_metadata import HOOK_MAX_CHARS, HOOK_MAX_WORDS, SHORTS_TAG, TITLE_MAX

    missing = [k for k in REQUIRED if not teaser.get(k)]
    if missing:
        return [f"missing {', '.join(missing)}"]
    p: list[str] = []
    vid, ch = teaser["long_form_video_id"], teaser["channel"]
    if ch not in CHANNELS:
        p.append(f"unknown channel {ch!r}")
    words = len(teaser["script"].split())
    if not WORDS[0] <= words <= WORDS[1]:
        p.append(f"script is {words} words, needs {WORDS[0]}-{WORDS[1]}")
    est = estimated_seconds(teaser)
    if est is not None and not EST_SECONDS[0] <= est <= EST_SECONDS[1]:
        p.append(f"script reads in about {est:.1f} s in the {ch} voice, needs "
                 f"{EST_SECONDS[0]:.0f}-{EST_SECONDS[1]:.0f} s")
    if not teaser["script"].rstrip().endswith(CLOSING_LINE):
        p.append("script must end by pointing to the full video")
    hook = teaser["on_screen_hook"]
    if len(hook.split()) > HOOK_MAX_WORDS or len(hook) > HOOK_MAX_CHARS:
        p.append(f"hook {hook!r} is too long for the hook card")
    if len(teaser["title"]) > TITLE_MAX - len(" " + SHORTS_TAG):
        p.append("title too long to keep #Shorts")
    if not teaser["topic"].startswith("Teaser: "):
        p.append("topic must start with 'Teaser: ' so it never matches a daily Short's topic")
    desc = teaser["description"]
    if f"https://youtu.be/{vid}" not in desc:
        p.append("description must link the long-form")
    if "💪" not in desc:
        p.append("description needs the 💪 closing line")
    tags = hashtags(desc)
    if not 5 <= len(tags) <= 10:
        p.append(f"description ends with {len(tags)} hashtags, needs 5-10")
    elif ch in CHANNEL_TAG and tags[0] != CHANNEL_TAG[ch]:
        p.append(f"first hashtag must be {CHANNEL_TAG.get(ch)}")
    for field in ("title", "on_screen_hook", "script", "description"):
        p.extend(copy_problems(field, teaser[field]))
    if len(teaser["broll_queries"]) < 4:
        p.append("needs at least 4 b-roll searches")
    try:
        if parse_ct(teaser["publish_at_ct"]) < parse_ct(teaser["long_form_public_ct"]) + MIN_GAP_AFTER_LONGFORM:
            p.append("would go public before (or within an hour of) its long-form")
    except ValueError as exc:
        p.append(f"bad time: {exc}")
    return p


def release_rows(path: Path = RELEASES_DOC) -> dict[str, dict[str, str]]:
    """video_id -> {channel, status, when} from the long-form release chart."""
    rows: dict[str, dict[str, str]] = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and re.fullmatch(r"[\w-]{11}", cells[0]):
            rows[cells[0]] = {"channel": cells[1], "title": cells[2], "status": cells[3], "when": cells[4]}
    return rows


def longform_ready(teaser: dict[str, Any], rows: dict[str, dict[str, str]] | None = None) -> str | None:
    """None if the long-form is public or booked to go public before the teaser; else why not."""
    rows = release_rows() if rows is None else rows
    row = rows.get(teaser["long_form_video_id"])
    if not row or row["status"] not in ("public", "scheduled"):
        return "the long-form isn't public or scheduled in docs/longform_releases.md"
    if row["channel"] != teaser["channel"]:
        return f"the long-form is on {row['channel']}, the teaser on {teaser['channel']}"
    try:
        lf = parse_ct(row["when"])
    except ValueError:
        return f"can't read the long-form time {row['when']!r}"
    if parse_ct(teaser["publish_at_ct"]) < lf + MIN_GAP_AFTER_LONGFORM:
        return f"the long-form goes public {row['when']} CT, after this teaser"
    return None


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

def _load_channel_config(channel: str) -> dict[str, Any]:
    """channels/<channel>.yaml with the voice id from the environment (as pipeline.py does)."""
    import os

    import yaml
    cfg = yaml.safe_load((Path(__file__).parent / "channels" / f"{channel}.yaml").read_text(encoding="utf-8")) or {}
    env_voice = os.environ.get(f"ELEVENLABS_VOICE_ID_{channel.upper()}", "").strip()
    if env_voice:
        cfg["voice_id"] = env_voice
    return cfg


def _recent_clip_ids(channel: str) -> set[str]:
    import variety
    ids: set[str] = set()
    for past in variety.load_history(channel)[:RECENT_FOOTAGE_VIDEOS]:
        for rec in past.get("footage") or []:
            if isinstance(rec, dict) and rec.get("id"):
                ids.add(str(rec["id"]))
    return ids


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, timeout=300)


def _video_codec(path: str) -> dict[str, Any]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=codec_name,width,height,r_frame_rate", "-of", "json", path],
                         capture_output=True, text=True, timeout=60)
    streams = json.loads(out.stdout or "{}").get("streams") or [{}]
    return streams[0]


def teaser_holds(qa: dict[str, Any]) -> list[str]:
    """Teaser-only checks on top of the polish gate."""
    holds = []
    dur = float(qa.get("duration") or 0)
    if not SECONDS[0] <= dur <= SECONDS[1]:
        holds.append(f"runs {dur:.1f} s, a teaser needs about 30-45 s")
    lufs, tp = qa.get("integrated_lufs"), qa.get("true_peak")
    if lufs is None or not LUFS_RANGE[0] <= float(lufs) <= LUFS_RANGE[1]:
        holds.append(f"loudness {lufs} LUFS, needs -14")
    if tp is None or float(tp) > TRUE_PEAK_MAX:
        holds.append(f"true peak {tp} dBTP, needs {TRUE_PEAK_MAX} or lower")
    codec = qa.get("codec") or {}
    if codec and codec.get("codec_name") != "h264":
        holds.append(f"video codec {codec.get('codec_name')}, needs H.264")
    if codec and (int(codec.get("width") or 0), int(codec.get("height") or 0)) != (1080, 1920):
        holds.append(f"frame {codec.get('width')}x{codec.get('height')}, needs 1080x1920")
    return holds


def video_filename(teaser: dict[str, Any]) -> str:
    """The teaser's file name: a keyword slug of its title. YouTube reads the
    uploaded file's name, so it is never the long-form's id (owner's rule)."""
    from yt_metadata import clean_title, keyword_filename
    return keyword_filename(clean_title(teaser["title"], is_short=True))


def render(teaser: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    """Build one teaser. Writes <title-slug>.mp4, <id>.qc.json, <id>.sheet.jpg, <id>.first.jpg."""
    import channel_catalog
    import polish_gate
    from fetch_footage import fetch_footage
    from final_qa import finish
    from generate_video import generate_video
    from generate_voice import generate_voice
    from media_quality import generate_music_bed
    from yt_metadata import clean_title, hook_card_text

    problems = validate(teaser)
    if problems:
        raise ValueError(f"{teaser.get('long_form_video_id')}: " + "; ".join(problems))
    vid, ch = teaser["long_form_video_id"], teaser["channel"]
    out_dir.mkdir(parents=True, exist_ok=True)
    work = ROOT / "temp" / "teasers" / vid
    work.mkdir(parents=True, exist_ok=True)
    cfg = _load_channel_config(ch)

    voice = generate_voice(teaser["script"], cfg.get("voice_id", ""), str(work / "voice.mp3"), channel=ch)
    records: list[dict[str, Any]] = []
    # Only the teaser's own searches: the one-word keyword fill pulled fighter jets and a
    # matcha journal into the first renders.
    clips = fetch_footage([], count=FOOTAGE_CLIPS, priority_queries=teaser["broll_queries"],
                          exclude_ids=_recent_clip_ids(ch) | skipped_clip_ids(teaser), records_out=records,
                          accept=footage_filter(teaser))
    music = None
    try:
        music = generate_music_bed(ch, str(work / "music.mp3"))
    except Exception as exc:  # noqa: BLE001  (renders without a bed, as the daily Shorts do)
        print(f"[teaser] music bed failed (non-fatal): {exc}")
    title = clean_title(teaser["title"], is_short=True)
    final = out_dir / video_filename(teaser)
    video = generate_video(footage_paths=clips, voice_path=voice, script=teaser["script"],
                           channel_config=cfg, output_path=str(final),
                           hook_text=hook_card_text(teaser["on_screen_hook"], title), music_path=music)
    video, qa, qa_warnings = finish(video, "short")
    qa_all = dict(qa)
    qa_all.update(polish_gate.measure_defects(video))
    holds, notes = polish_gate.assess(qa_all, qa_warnings, {
        "word_count": len(teaser["script"].split()),
        "clip_count": len(set(clips)),
        "footage_source": "stock",
        "repeat_of": channel_catalog.published_before(ch, teaser["topic"], title),
    })
    qa_all["codec"] = _video_codec(video)
    holds += teaser_holds(qa_all)
    if Path(video) != final:
        Path(video).replace(final)
    for leftover in out_dir.glob(f"{final.stem}.*.mp4"):          # final_qa's .orig / .lufs copies
        leftover.unlink(missing_ok=True)
    _ffmpeg("-i", str(final), "-vf", "fps=1/3,scale=216:-1,tile=5x3", "-frames:v", "1",
            str(out_dir / f"{vid}.sheet.jpg"))
    _ffmpeg("-ss", "0.1", "-i", str(final), "-frames:v", "1", "-vf", "scale=540:-1",
            str(out_dir / f"{vid}.first.jpg"))
    report = {
        "long_form_video_id": vid, "channel": ch, "title": title, "file": final.name,
        "publish_at_ct": teaser["publish_at_ct"], "rendered_at": datetime.now(timezone.utc).isoformat(),
        "holds": holds, "notes": notes, "qa_warnings": qa_warnings,
        "qa": {k: qa_all.get(k) for k in ("duration", "integrated_lufs", "true_peak", "opening_motion",
                                          "first_frame_luma", "width", "height", "codec")},
        "footage": records, "words": len(teaser["script"].split()),
    }
    (out_dir / f"{vid}.qc.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"[teaser] {vid} ({ch}): {report['qa'].get('duration')} s, holds={holds or 'none'}")
    return report


# ---------------------------------------------------------------------------
# Upload (only after the owner's yes)
# ---------------------------------------------------------------------------

def upload_blockers(teaser: dict[str, Any], report: dict[str, Any], qa_now: dict[str, Any],
                    now: datetime, rows: dict[str, dict[str, str]] | None = None,
                    video_name: str | None = None) -> list[str]:
    from yt_metadata import clean_title, filename_problem
    b = validate(teaser)
    if video_name is not None:
        why = filename_problem(video_name, clean_title(teaser["title"], is_short=True))
        if why:
            b.append(why)
    if report.get("long_form_video_id") != teaser["long_form_video_id"]:
        b.append("the QC report is for a different video")
    if report.get("holds"):
        b.append("the render was held: " + "; ".join(report["holds"]))
    b += teaser_holds(qa_now)
    if parse_ct(teaser["publish_at_ct"]) <= now + timedelta(minutes=30):
        b.append(f"publish time {teaser['publish_at_ct']} CT is in the past or under 30 minutes away")
    why = longform_ready(teaser, rows)
    if why:
        b.append(why)
    return b


def log_row(teaser: dict[str, Any], video_id: str, report: dict[str, Any], publish_at: str) -> dict[str, Any]:
    from yt_metadata import clean_title
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "channel": teaser["channel"], "upload_channel": teaser["channel"],
        "kind": KIND, "status": "success", "source": KIND,
        "topic": teaser["topic"],
        "title_a": clean_title(teaser["title"], is_short=True), "title_b": clean_title(teaser["title"], is_short=True),
        "title_used": "a", "on_screen_hook": teaser["on_screen_hook"],
        "opening_line": teaser["script"].split(".")[0] + ".",
        "youtube_video_id": video_id, "public_at": publish_at,
        "long_form_video_id": teaser["long_form_video_id"],
        "footage": report.get("footage") or [], "footage_source": "stock",
        "qa": report.get("qa"), "polish": {"holds": [], "notes": report.get("notes") or [], "enforced": True},
    }


def upload(teaser: dict[str, Any], from_dir: Path, now: datetime | None = None) -> str:
    from final_qa import measure
    from upload_youtube import upload_video
    from yt_metadata import clean_title

    vid = teaser["long_form_video_id"]
    qc = from_dir / f"{vid}.qc.json"
    if not qc.exists():
        raise FileNotFoundError(f"{vid}: QC report missing in {from_dir}")
    report = json.loads(qc.read_text(encoding="utf-8"))
    video = from_dir / (report.get("file") or video_filename(teaser))
    legacy = from_dir / f"{vid}.mp4"                     # renders made before the naming rule
    if not video.exists() and legacy.exists():
        video = legacy.replace(from_dir / video_filename(teaser))
    if not video.exists():
        raise FileNotFoundError(f"{vid}: reviewed render {video.name} missing in {from_dir}")
    qa_now = measure(str(video))
    qa_now["codec"] = _video_codec(str(video))
    blockers = upload_blockers(teaser, report, qa_now, now or datetime.now(timezone.utc), video_name=video.name)
    if blockers:
        raise RuntimeError(f"{vid}: not uploaded: " + "; ".join(blockers))
    cfg = _load_channel_config(teaser["channel"])
    publish_at = publish_at_utc(teaser)
    short_id = upload_video(
        video_path=str(video), title=clean_title(teaser["title"], is_short=True),
        description=teaser["description"], tags=teaser["tags"], channel=teaser["channel"],
        privacy_status="private", category_id=str(cfg.get("youtube_category_id") or "") or None,
        publish_at=publish_at, is_short=True,
    )
    with PIPELINE_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(log_row(teaser, short_id, report, publish_at)) + "\n")
    print(f"[teaser] uploaded {short_id} on {teaser['channel']}, public {teaser['publish_at_ct']} CT; "
          f"set its related video to https://youtu.be/{vid} in Studio")
    return short_id


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _select(ids: str) -> list[dict[str, Any]]:
    if ids.strip().lower() in ("", "all"):
        return load_all()
    return [load(i.strip()) for i in ids.split(",") if i.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    r = sub.add_parser("render")
    r.add_argument("--ids", default="all")
    r.add_argument("--out", default="temp/teasers/out")
    u = sub.add_parser("upload")
    u.add_argument("--ids", required=True)
    u.add_argument("--from-dir", required=True)
    u.add_argument("--confirm", default="")
    a = ap.parse_args(argv)

    if a.cmd == "validate":
        bad = 0
        for t in load_all():
            p = validate(t)
            bad += bool(p)
            print(f"{t.get('long_form_video_id')}: {'ok' if not p else '; '.join(p)}")
        return 1 if bad else 0

    if a.cmd == "render":
        failed = 0
        for t in _select(a.ids):
            try:
                render(t, Path(a.out))
            except Exception as exc:  # noqa: BLE001  (one bad render doesn't stop the rest)
                failed += 1
                print(f"::error::teaser {t.get('long_form_video_id')} failed: {exc}")
        return 1 if failed else 0

    if a.confirm != "PUBLISH":
        print("Upload makes these Shorts go public on schedule. Pass --confirm PUBLISH to run it.")
        return 2
    failed = 0
    for t in _select(a.ids):
        try:
            upload(t, Path(a.from_dir))
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"::error::{exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
