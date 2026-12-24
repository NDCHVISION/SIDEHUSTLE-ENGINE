"""
youtube/channel_catalog.py

The YouTube schedule and catalog for NDCH Finance, NDCH Tech and NDCH Luxury:
what is scheduled, what has been published on each channel, and what has
already been repeated. It's built from the logs the workflows commit
(pipeline_log.jsonl, longform_log.jsonl, the v2 upload queue), so it is
never edited by hand:

    python youtube/channel_catalog.py --write     # rewrites docs/YOUTUBE_SCHEDULE.md
    python youtube/channel_catalog.py --check     # exit 1 if the file is stale

The Daily Upload and Long-form workflows regenerate it after every run.

It also answers "has this channel already published this?" for the polish
gate (published_before), so a topic or title that already went out on a
YouTube channel is held instead of being published again.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
PIPELINE_LOG = ROOT / "pipeline_log.jsonl"
LONGFORM_LOG = ROOT / "longform_log.jsonl"
UPLOAD_QUEUE = ROOT / "youtube" / "v2" / "config" / "upload_queue.json"
OUT = ROOT / "docs" / "YOUTUBE_SCHEDULE.md"
REVIEWS = ROOT / "docs" / "channel_reviews"
RELEASES = ROOT / "docs" / "longform_releases.md"
WORKFLOWS = ROOT / ".github" / "workflows"
CHANNELS = ("finance", "tech", "luxury")
TITLE_OF = {"finance": "NDCH Finance", "tech": "NDCH Tech", "luxury": "NDCH Luxury"}
CT = timezone(timedelta(hours=-6))  # America/Chicago, standard time (the channels' home zone)


def norm(text: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower())).strip()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict):
            rows.append(d)
    return rows


def youtube_channel(row: dict[str, Any]) -> str:
    """The channel key ('finance'|'tech'|'luxury') a logged Short actually went to."""
    title = str(row.get("youtube_channel_title") or "").strip().lower()
    for key, name in TITLE_OF.items():
        if title == name.lower():
            return key
    return str(row.get("upload_channel") or row.get("channel") or "").lower()


def title_used(row: dict[str, Any]) -> str:
    if row.get("title"):
        return str(row["title"])
    arm = row.get("title_used")
    return str(row.get("title_b") if arm == "b" else row.get("title_a") or "")


def shorts(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every Short that reached YouTube (published or held), oldest first."""
    out = []
    for r in rows:
        vid = r.get("youtube_video_id")
        if not vid:
            continue
        out.append({
            "when": str(r.get("timestamp") or ""),
            "channel": youtube_channel(r),
            "niche": str(r.get("channel") or ""),
            "topic": str(r.get("topic") or ""),
            "title": title_used(r),
            "video_id": str(vid),
            "status": "held for review" if r.get("status") == "held_for_review" else "uploaded",
        })
    return sorted(out, key=lambda s: s["when"])


def longforms(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if not r.get("video_id") or not r.get("timestamp"):
            continue
        out.append({
            "when": str(r["timestamp"]),
            "channel": str(r.get("channel") or "").lower(),
            "topic": str(r.get("topic") or ""),
            "title": str(r.get("title") or ""),
            "video_id": str(r["video_id"]),
            "minutes": round(float(r.get("duration_s") or 0) / 60, 1),
        })
    return sorted(out, key=lambda s: s["when"])


def made_private() -> dict[str, str]:
    """Video IDs listed under 'Video IDs made private' in docs/channel_reviews/*.md -> review date."""
    out: dict[str, str] = {}
    for path in sorted(REVIEWS.glob("*.md")) if REVIEWS.exists() else []:
        text = path.read_text(encoding="utf-8")
        if "## Video IDs made private" not in text or path.stem.endswith("_retire_proposal"):
            continue
        block = text.split("## Video IDs made private", 1)[1].split("\n## ", 1)[0]
        waiting = re.search(r"^Status: pending([^(\n]*)", text, re.M)   # "pending" = all, "pending luxury" = that channel
        if waiting:
            names = waiting.group(1).lower().split()
            block = "\n".join(ln for ln in block.splitlines() if names and not any(f"**{n}" in ln.lower() for n in names))
        for vid in re.findall(r"(?<![\w-])[A-Za-z0-9_-]{11}(?![\w-])", block):
            out[vid] = path.name[:10]
    return out


def longform_releases(path: Path | None = None) -> dict[str, str]:
    """Video ID -> 'public 2026-12-02 19:03 CT' style status, from docs/longform_releases.md."""
    path = path or RELEASES
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or not re.fullmatch(r"[A-Za-z0-9_-]{11}", cells[0]):
            continue
        status, when = cells[3].lower(), cells[4]
        if status in ("public", "scheduled"):
            out[cells[0]] = f"{status} {when} CT" if when else status
    return out


def published_before(channel: str, topic: str, title: str,
                     rows: Iterable[dict[str, Any]] | None = None) -> list[str]:
    """Earlier Shorts on this YouTube channel with the same topic or title, as
    'YYYY-MM-DD video_id (topic|title)' strings; empty if it's new."""
    rows = read_jsonl(PIPELINE_LOG) if rows is None else rows
    t_key, ti_key = norm(topic), norm(title)
    hits = []
    for s in shorts(rows):
        if s["channel"] != channel:
            continue
        what = []
        if t_key and norm(s["topic"]) == t_key:
            what.append("topic")
        if ti_key and norm(s["title"]) == ti_key:
            what.append("title")
        if what:
            hits.append(f"{s['when'][:10]} {s['video_id']} ({'+'.join(what)})")
    return hits


def repeats(items: list[dict[str, Any]]) -> dict[str, list[tuple[str, list[dict[str, Any]]]]]:
    """Per channel: topics published more than once there, most repeated first."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for s in items:
        groups[(s["channel"], norm(s["topic"]))].append(s)
    out: dict[str, list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    for (ch, _), group in groups.items():
        if len(group) > 1:
            out[ch].append((group[-1]["topic"], group))
    for ch in out:
        out[ch].sort(key=lambda g: (-len(g[1]), g[1][-1]["when"]))
    return out


def _ct(ts: str) -> str:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(CT).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return ts[:16]


def _cron_times(workflow: str) -> list[str]:
    """'cron:' lines of a workflow as 'days HH:MM CT' strings."""
    path = WORKFLOWS / workflow
    if not path.exists():
        return []
    out = []
    for m in re.finditer(r"cron:\s*'([^']+)'", path.read_text(encoding="utf-8")):
        minute, hour, _dom, _mon, dow = m.group(1).split()[:5]
        if not (minute.isdigit() and hour.isdigit()):
            continue
        h = (int(hour) - 6) % 24
        days = {"*": "daily", "1,3,5": "Mon/Wed/Fri", "1-5": "Mon–Fri"}.get(dow, f"days {dow}")
        out.append(f"{days} {h % 12 or 12}:{int(minute):02d} {'AM' if h < 12 else 'PM'} CT")
    return out


def _cell(text: str, width: int = 90) -> str:
    text = " ".join(str(text).split()).replace("|", "/")
    return text if len(text) <= width else text[: width - 1] + "…"


def render(pipeline_rows: list[dict[str, Any]], longform_rows: list[dict[str, Any]],
           queue: list[dict[str, Any]], private: dict[str, str] | None = None,
           releases: dict[str, str] | None = None) -> str:
    items = shorts(pipeline_rows)
    for s in items:
        if private and s["video_id"] in private:
            s["status"] = f"made private {private[s['video_id']]}"
    lfs = longforms(longform_rows)
    reps = repeats(items)
    lines = [
        "# YouTube schedule and catalog: NDCH Finance · NDCH Tech · NDCH Luxury",
        "",
        "Generated by `python youtube/channel_catalog.py --write` from `pipeline_log.jsonl`, "
        "`longform_log.jsonl` and the v2 upload queue. **Don't edit by hand**; the Daily Upload "
        "and Long-form workflows rebuild it after every run.",
        "",
        "Long-form status (public or scheduled, with the time) comes from `docs/longform_releases.md`, "
        "the release chart kept by hand; anything not listed there is private for review.",
        "",
        "It lists every upload the pipeline logged. Videos later made private in a cleanup are marked "
        "(from `docs/channel_reviews/`); any removed in YouTube Studio by hand still show as uploaded, "
        "so the live channel pages can show fewer.",
        "",
        "Before a topic or title goes out, check it isn't already listed under that channel below. "
        "The polish gate (`youtube/polish_gate.py`) does this automatically and holds any repeat as private.",
        "",
        "## Schedule",
        "",
        "| What | When | Where it goes |",
        "| --- | --- | --- |",
    ]
    daily = _cron_times("daily_upload.yml")
    if daily:
        lines.append(f"| Daily Short, 1 per channel per day | runs {daily[0]} (main); backups "
                     f"{', '.join(t.split(' ', 1)[1] for t in daily[1:])} | uploads private, then "
                     "goes public on its scheduled time; held videos stay private for review |")
    lf = _cron_times("longform.yml")
    if lf:
        lines.append(f"| Long-form video | {', '.join(lf)} | uploaded private for review |")
    lines += [
        "| Channel rotation experiment | see `youtube/experiment.yaml` | while it runs, each niche's "
        "Short posts to another channel each day; the tables below list where each video actually went |",
        "",
    ]
    pending = [q for q in queue if str(q.get("status", "")).lower() not in ("uploaded", "published", "done")]
    lines += ["## Queued (v2 renders waiting to upload)", ""]
    if pending:
        lines += ["| Channel | Title | Status |", "| --- | --- | --- |"]
        for q in pending:
            lines.append(f"| {TITLE_OF.get(str(q.get('channel')), q.get('channel'))} | "
                         f"{_cell(q.get('title_a') or q.get('topic_id') or '')} | {q.get('status', '')} |")
    else:
        lines.append("Nothing queued. The daily Short is generated on the day.")
    lines.append("")

    for ch in CHANNELS:
        mine = [s for s in items if s["channel"] == ch]
        mine_lf = [s for s in lfs if s["channel"] == ch]
        topics = {norm(s["topic"]) for s in mine}
        lines += [
            f"## {TITLE_OF[ch]}",
            "",
            f"{len(mine)} Shorts on this channel ({len(topics)} different topics), {len(mine_lf)} long-form.",
            "",
        ]
        ch_reps = reps.get(ch, [])
        if ch_reps:
            extra = sum(len(g) - 1 for _, g in ch_reps)
            lines += [f"**Repeated topics on this channel:** {len(ch_reps)} topics, {extra} extra uploads. Most recent first:", ""]
            recent_first = sorted(ch_reps, key=lambda g: g[1][-1]["when"], reverse=True)
            for topic, group in recent_first[:15]:
                ids = ", ".join(f"[{g['video_id']}](https://youtu.be/{g['video_id']}) {g['when'][:10]}" for g in group[-4:])
                lines.append(f"- ×{len(group)} {_cell(topic, 80)}: {ids}")
            if len(recent_first) > 15:
                lines.append(f"- …and {len(recent_first) - 15} more older repeated topics")
            lines.append("")
        if mine_lf:
            lines += ["### Long-form", "", "| Uploaded (CT) | Title | Minutes | Video | Status |",
                      "| --- | --- | --- | --- | --- |"]
            for s in reversed(mine_lf):
                status = (releases or {}).get(s["video_id"], "private for review")
                lines.append(f"| {_ct(s['when'])} | {_cell(s['title'])} | {s['minutes']} | "
                             f"[{s['video_id']}](https://youtu.be/{s['video_id']}) | {status} |")
            lines.append("")
        lines += ["### Shorts, newest first", "",
                  "| Uploaded (CT) | Niche | Topic | Title | Video | Status |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for s in reversed(mine):
            lines.append(f"| {_ct(s['when'])} | {s['niche']} | {_cell(s['topic'], 70)} | {_cell(s['title'], 60)} | "
                         f"[{s['video_id']}](https://youtu.be/{s['video_id']}) | {s['status']} |")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def build() -> str:
    try:
        queue = json.loads(UPLOAD_QUEUE.read_text(encoding="utf-8")) if UPLOAD_QUEUE.exists() else []
    except ValueError:
        queue = []
    return render(read_jsonl(PIPELINE_LOG), read_jsonl(LONGFORM_LOG),
                  queue if isinstance(queue, list) else [], made_private(), longform_releases())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help=f"rewrite {OUT.relative_to(ROOT)}")
    ap.add_argument("--check", action="store_true", help="exit 1 if the file is out of date")
    a = ap.parse_args(argv)
    text = build()
    if a.check:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("up to date" if ok else f"{OUT.relative_to(ROOT)} is stale: run --write")
        return 0 if ok else 1
    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)}")
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
