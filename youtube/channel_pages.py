"""
youtube/channel_pages.py
Make the three channel pages match youtube/channel_pages.yaml, and retire weak Shorts.

  pages    banner, description, keywords, trailer, playlists, home sections, listed covers
  propose  apply the retirement rule to today's numbers and write a review file (changes nothing)
  retire   set the Shorts listed in docs/channel_reviews/<file>.md to private (never deletes)

Dry run unless --go. Before changing anything it saves the page as it was to
docs/channel_pages_backup/, so it can be put back. Safe to run again: what already matches
is left alone, playlists are matched by title, and it only ever adds to them.

Quota (10,000 units a day for everything but uploads and search; resets 2 AM Central):
every write costs 50. --max-writes stops a run before it can starve the daily uploads.

    python youtube/channel_pages.py pages --channel tech
    python youtube/channel_pages.py pages --channel tech --go
    python youtube/channel_pages.py retire --channel tech --list 2026-12-24_retired_shorts --go
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).parent))

from reschedule import CHANNELS, READ_ONLY_STATUS, youtube_service  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PAGES = Path(__file__).with_name("channel_pages.yaml")
BACKUP = ROOT / "docs" / "channel_pages_backup"
REVIEWS = ROOT / "docs" / "channel_reviews"
BANNERS = ROOT / "assets" / "channel_art"


class Budget(Exception):
    """The write limit for this run is used up."""


class Writer:
    """Runs writes, or only prints them on a dry run, and counts them."""

    def __init__(self, go: bool, limit: int):
        self.go, self.limit, self.n = go, limit, 0

    def __call__(self, what: str, request) -> dict | None:
        if self.n >= self.limit:
            raise Budget
        self.n += 1
        print(("  " if self.go else "  would ") + what)
        if not self.go:
            return None
        for wait in (3, 8, 0):
            try:
                return request().execute()
            except Exception as exc:  # noqa: BLE001
                code = getattr(getattr(exc, "resp", None), "status", 0)
                if int(code or 0) in (409, 500, 503) and wait:           # playlists answer 409 when hurried
                    time.sleep(wait)
                    continue
                raise
        return None


def _all(method, **kw) -> list[dict]:
    out, token = [], None
    while True:
        r = method(**kw, maxResults=50, **({"pageToken": token} if token else {})).execute()
        out += r.get("items", [])
        token = r.get("nextPageToken")
        if not token:
            return out


def retired_ids(text: str, channel: str) -> list[str]:
    """Ids for one channel from the review's '## Video IDs made private' block."""
    block = text.split("## Video IDs made private", 1)[1].split("\n## ", 1)[0]
    m = re.search(rf"\*\*{channel}[^*]*\*\*\s*(.+)", block, re.I)
    return re.findall(r"(?<![\w-])[\w-]{11}(?![\w-])", m.group(1)) if m else []


def do_retire(yt, channel: str, ids: list[str], write: Writer) -> list[str]:
    protected = {v for p in yaml.safe_load(PAGES.read_text(encoding="utf-8"))[channel]["playlists"] for v in p["videos"]}
    clash = protected & set(ids)
    if clash:
        raise SystemExit(f"on a playlist, so not retired: {sorted(clash)}")
    changed = []
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="status,snippet,contentDetails", id=",".join(ids[i:i + 50])).execute().get("items", []):
            if v["status"]["privacyStatus"] != "public":
                continue
            if "H" in v["contentDetails"]["duration"] or int((re.search(r"(\d+)M", v["contentDetails"]["duration"]) or [0, 0])[1]) >= 3:
                print(f"  kept {v['id']}: a long video, its watch hours count")
                continue
            body = {k: x for k, x in v["status"].items() if k not in READ_ONLY_STATUS and k != "publishAt"}
            body["privacyStatus"] = "private"
            write(f"private: {v['id']} {v['snippet']['title'][:60]}",
                  lambda v=v, body=body: yt.videos().update(part="status", body={"id": v["id"], "status": body}))
            changed.append(v["id"])
    return changed


MAX_ROWS = 10          # home page rows YouTube keeps; 8 are its own defaults (seen Dec 24, 2026)
MIN_AGE_DAYS = 14
BAR = {"finance": 50, "tech": 50, "luxury": 100}       # Luxury's library is older and deeper


def propose(videos: list[dict], channel: str, protected: set[str], now: datetime | None = None) -> list[tuple]:
    """(id, views, date, title) of public Shorts under the channel's bar after two weeks."""
    now, out = now or datetime.now(timezone.utc), []
    for v in videos:
        d, s = v["contentDetails"]["duration"], v["snippet"]
        minutes = int((re.search(r"(\d+)M", d) or [0, 0])[1]) + 60 * ("H" in d)
        age = (now - datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00"))).days
        views = int(v.get("statistics", {}).get("viewCount", 0))
        if v["status"]["privacyStatus"] == "public" and minutes < 3 and age >= MIN_AGE_DAYS and views < BAR[channel] and v["id"] not in protected:
            out.append((v["id"], views, s["publishedAt"][:10], s["title"].replace(" #Shorts", "")))
    return sorted(out, key=lambda r: r[1])


def do_propose(yt, channel: str) -> list[tuple]:
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in _all(yt.playlistItems().list, part="contentDetails", playlistId=up)]
    videos: list[dict] = []
    for i in range(0, len(ids), 50):
        videos += yt.videos().list(part="status,snippet,contentDetails,statistics", id=",".join(ids[i:i + 50])).execute().get("items", [])
    protected = {v for p in yaml.safe_load(PAGES.read_text(encoding="utf-8"))[channel]["playlists"] for v in p["videos"]}
    rows = propose(videos, channel, protected)
    for r in rows:
        print(f"  {r[1]:>5}  {r[2]}  {r[0]}  {r[3][:60]}")
    return rows


def write_proposal(found: dict[str, list[tuple]]) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# Shorts to retire, proposed {day}", "", "Proposed by `channel_pages.py propose`; nothing has changed on YouTube. Look it over, "
             "take out any id worth keeping, then run the Channel Pages workflow with `retire` and this file's name.", "",
             f"Rule: public Shorts at least {MIN_AGE_DAYS} days old and under {BAR['finance']} views (Finance, Tech) or {BAR['luxury']} (Luxury), "
             "not on a playlist. Long videos are never retired.", "", "## Video IDs made private", ""]
    lines += [f"**{ch.title()} ({len(r)}):** " + ", ".join(x[0] for x in r) + "\n" for ch, r in found.items() if r]
    lines += ["## Titles", ""] + [f"- {ch}: {x[1]} views, {x[2]}, {x[3]} ({x[0]})" for ch, r in found.items() for x in r]
    path = REVIEWS / f"{day}_retire_proposal.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _cover(channel: str, vid: str, spec: list, out: Path) -> str:
    from covers import render_cover, render_short_cover
    text, hero, layout = spec
    path = str(out / f"{vid}.jpg")
    return render_short_cover(text, channel, hero, path) if layout == "short" else render_cover(None, text, layout, channel, hero, path)


def do_pages(yt, channel: str, write: Writer, parts: set[str]) -> None:
    from googleapiclient.http import MediaFileUpload

    conf = yaml.safe_load(PAGES.read_text(encoding="utf-8"))
    want = conf[channel]
    me = yt.channels().list(part="snippet,brandingSettings,statistics", mine=True).execute()["items"][0]
    if channel not in me["snippet"]["title"].lower():
        raise SystemExit(f"these credentials open {me['snippet']['title']!r}, not {channel}")
    playlists = _all(yt.playlists().list, part="snippet,status", mine=True)
    sections = yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", [])
    BACKUP.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    (BACKUP / f"{channel}_{stamp}.json").write_text(json.dumps(
        {"channel": me, "playlists": playlists, "sections": sections}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{me['snippet']['title']}: {me['statistics'].get('videoCount')} videos, {len(playlists)} playlists, {len(sections)} sections")

    if "branding" in parts:
        b = me["brandingSettings"]
        b.pop("hints", None)
        ch, new = b["channel"], {"description": want["description"].strip(), "keywords": want["keywords"], "unsubscribedTrailer": want["trailer"]}
        art, mark = BANNERS / f"banner_{channel}.jpg", BACKUP / f"banner_{channel}.sha"
        import hashlib
        sha = hashlib.sha256(art.read_bytes()).hexdigest()
        fresh = not mark.exists() or mark.read_text().strip() != sha
        if fresh:
            up = write("banner upload", lambda: yt.channelBanners().insert(media_body=MediaFileUpload(str(art), mimetype="image/jpeg")))
            if up:
                b.setdefault("image", {})["bannerExternalUrl"] = up["url"]
        same = {**new, "keywords": shlex.split(new["keywords"])}
        live = {**ch, "keywords": shlex.split(ch.get("keywords") or "")}   # YouTube drops quotes around single words
        if fresh or any(live.get(k) != v for k, v in same.items()):
            ch.update(new)
            ch.setdefault("country", "US")
            write("banner, description, keywords, trailer", lambda: yt.channels().update(part="brandingSettings", body={"id": me["id"], "brandingSettings": b}))
            if write.go:
                mark.write_text(sha + "\n")

    ids: list[str] = []
    if "playlists" in parts:
        by_title = {p["snippet"]["title"]: p for p in playlists}
        for p in want["playlists"]:
            have = by_title.get(p["title"])
            body = {"snippet": {"title": p["title"], "description": p["about"], "defaultLanguage": "en"}, "status": {"privacyStatus": "public"}}
            if not have:
                have = write(f"new playlist: {p['title']}", lambda: yt.playlists().insert(part="snippet,status", body=body))
                inside: set[str] = set()
            else:
                inside = {i["contentDetails"]["videoId"] for i in _all(yt.playlistItems().list, part="contentDetails", playlistId=have["id"])}
            pid = (have or {}).get("id", "(new)")
            ids.append(pid)
            for v in p["videos"]:
                if v not in inside:
                    write(f"  + {v}", lambda v=v: yt.playlistItems().insert(part="snippet", body={
                        "snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": v}}}))

        shown = [((s.get("contentDetails") or {}).get("playlists") or [None])[0] for s in sections]
        room = MAX_ROWS - len(sections)   # past the cap YouTube accepts the call and drops the row
        for n, pid in enumerate(ids):
            if pid not in shown and room > 0:
                room -= 1
                try:
                    write(f"home row {n + 1}: {want['playlists'][n]['title']}", lambda n=n, pid=pid: yt.channelSections().insert(
                        part="snippet,contentDetails", body={"snippet": {"type": "singlePlaylist", "position": n}, "contentDetails": {"playlists": [pid]}}))
                except Budget:
                    raise
                except Exception as exc:  # noqa: BLE001  (a page holds 12 rows; the rest of the page still matters)
                    print(f"::warning::home row not added: {exc}")

    if "covers" in parts:
        done = BACKUP / "covers_set.json"
        placed = json.loads(done.read_text()) if done.exists() else []
        out = ROOT / "temp" / "page_covers"
        out.mkdir(parents=True, exist_ok=True)
        for vid, spec in ((conf.get("covers") or {}).get(channel) or {}).items():
            key = f"{vid}:{'|'.join(spec)}"
            if key in placed:
                continue
            path = _cover(channel, vid, spec, out)
            write(f"cover: {vid} {spec[0]!r}", lambda vid=vid, path=path: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(path, mimetype="image/jpeg")))
            if write.go:
                placed.append(key)
                done.write_text(json.dumps(placed, indent=1))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["pages", "propose", "retire"])
    ap.add_argument("--channel", required=True, choices=[*CHANNELS, "all"])
    ap.add_argument("--list", default="", help="review file name in docs/channel_reviews, without .md")
    ap.add_argument("--parts", default="branding,playlists,covers")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--max-writes", type=int, default=130)
    a = ap.parse_args(argv)
    write, failed = Writer(a.go, a.max_writes), []
    found: dict[str, list[tuple]] = {}
    for ch in CHANNELS if a.channel == "all" else [a.channel]:
        print(f"== {ch}")
        try:
            yt = youtube_service(ch)
            if a.what == "propose":
                found[ch] = do_propose(yt, ch)
            elif a.what == "pages":
                do_pages(yt, ch, write, set(a.parts.split(",")))
            else:
                text = (REVIEWS / f"{Path(a.list).name}.md").read_text(encoding="utf-8")
                print(f"  {len(do_retire(yt, ch, retired_ids(text, ch), write))} set to private" + ("" if a.go else " (dry run)"))
        except Budget:
            print(f"::warning::Stopped at {a.max_writes} writes; run it again to carry on")
            break
        except Exception as exc:  # noqa: BLE001
            print(f"::error::{ch}: {exc}")
            failed.append(ch)
    if any(found.values()):
        print(f"wrote {write_proposal(found).relative_to(ROOT)}")
    print(f"{write.n} writes, about {write.n * 50} quota units" + ("" if a.go else " (dry run: nothing changed)"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
