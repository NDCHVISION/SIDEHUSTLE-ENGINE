"""
youtube/trial_reels.py
Instagram Trial Reels lane: test openings on strangers, keep the winner.

A Trial Reel is shown only to people who don't follow the account and stays off
the grid. Each arm is judged on its own, so one Short can be tried with several
openings and the one strangers watch longest wins.

How a test runs (one per Short that clears the polish gate):

  1. ARMS. From the finished, polished Short, make up to two variants that change
     ONE thing, the opening: a "flash-forward" that puts one of the Short's own
     later lines in front (the punchiest line with a number, and the line with
     the most "you"), then plays the full Short. No re-render, no generation
     spend: it's an ffmpeg cut of the finished file. The control is the Short as is.
  2. GATE. Every variant goes through final_qa (loudness) and the same polish
     gate holds as the Short itself. A variant that misses a check is dropped.
  3. POST. The control posts as a trial right away; each variant is hosted on
     Vercel Blob and posts as a trial 24 h and 48 h later (spaced so Instagram
     doesn't read them as duplicates). Same caption, same first comment.
  4. JUDGE. 72 h after an arm posts, its insights are read. Once every arm is in,
     the winner is the highest average watch time (needs MIN_REACH people and a
     WIN_MARGIN lead, else "too close"), share rate breaks ties. Discord gets the
     winner's link: open it and tap "Share to everyone" (graduation is MANUAL by
     default; set trial.graduation: SS_PERFORMANCE to let Instagram decide).
  5. LEARN. Results append to trial_reels_log.jsonl and docs/TRIAL_REELS.md shows
     the running tally per arm type, so the winning opening style becomes a rule.

If Instagram refuses trials (account not eligible yet), the control posts as a
normal Reel, the variants are dropped, and Discord says so once per run.

Settings: `instagram.trial` in youtube/channels/<channel>.yaml.
State: Upstash Redis key trial_reels:<channel> (same store as the IG tokens).
CLI (used by .github/workflows/trial_reels.yml):
    python youtube/trial_reels.py --post-due      # post variants whose slot came
    python youtube/trial_reels.py --collect       # read insights, judge, report
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).parent.parent
LOG_PATH = ROOT / "trial_reels_log.jsonl"
DOC_PATH = ROOT / "docs" / "TRIAL_REELS.md"
CHANNELS = ("finance", "tech", "luxury")
REQUEST_TIMEOUT = 30

SPACING_HOURS = 24          # gap between arms of one test
JUDGE_AFTER_HOURS = 72      # Instagram's trial window
MIN_REACH = 50              # an arm seen by fewer people can't win
WIN_MARGIN = 0.10           # winner's avg watch time must lead by 10 %
FLASH_MIN_S, FLASH_MAX_S = 1.4, 4.0   # flash-forward line length
FLASH_MIN_WORDS, FLASH_MAX_WORDS = 4, 14
MAX_SECONDS = 60.0          # same ceiling as the polish gate
CTA_WORDS = re.compile(r"\b(follow|subscribe|comment|like|link|bio|save this|share this)\b", re.I)
INSIGHT_METRICS = ("reach", "views", "ig_reels_avg_watch_time", "shares", "saved",
                   "likes", "comments", "total_interactions")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def settings(channel: str) -> dict[str, Any]:
    import upload_instagram
    ig = upload_instagram._channel_settings(channel)
    t = ig.get("trial") if isinstance(ig.get("trial"), dict) else {}
    grad = str(t.get("graduation") or "MANUAL").upper()
    return {
        "enabled": bool(t.get("enabled")) and ig.get("enabled") is not False,
        "graduation": grad if grad in ("MANUAL", "SS_PERFORMANCE") else "MANUAL",
        "variants": max(0, min(2, int(t.get("variants", 2)))),
    }


# ---------------------------------------------------------------------------
# Picking flash-forward lines (pure, unit-tested)
# ---------------------------------------------------------------------------

def sentences(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group timed words into sentences: [{text, start, end, i0, i1}]."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if str(w.get("word", ""))[-1:] in ".!?…" or i == len(words) - 1:
            out.append({"text": " ".join(str(words[j]["word"]) for j in cur),
                        "start": float(words[cur[0]]["start"]), "end": float(words[cur[-1]]["end"]),
                        "i0": cur[0], "i1": cur[-1]})
            cur = []
    return out


def pick_flash_lines(words: list[dict[str, Any]], n: int = 2) -> list[dict[str, Any]]:
    """Up to n later lines worth opening on, each with a label ("number", "you").

    Never the first sentence (that's already the opening), never a call to
    action, only lines short enough to land in the first seconds.
    """
    sents = sentences(words)
    pool = []
    for k, s in enumerate(sents[1:], start=1):
        wc = len(s["text"].split())
        dur = s["end"] - s["start"]
        if not (FLASH_MIN_WORDS <= wc <= FLASH_MAX_WORDS and FLASH_MIN_S <= dur <= FLASH_MAX_S):
            continue
        if CTA_WORDS.search(s["text"]):
            continue
        # the cut ends at the next word's start (or a short tail), never mid-word
        nxt = float(words[s["i1"] + 1]["start"]) if s["i1"] + 1 < len(words) else s["end"] + 0.25
        pool.append({**s, "k": k, "cut_end": min(nxt, s["end"] + 0.25),
                     "has_number": bool(re.search(r"\d|\$|%|percent|million|billion|thousand", s["text"], re.I)),
                     "you": len(re.findall(r"\byou(r|'re|rs)?\b", s["text"], re.I)),
                     "question": s["text"].rstrip().endswith("?")})
    picks: list[dict[str, Any]] = []
    num = sorted((p for p in pool if p["has_number"]), key=lambda p: (-p["you"], p["k"]))
    if num:
        picks.append({**num[0], "label": "flash_number"})
    rest = [p for p in pool if all(p["k"] != q["k"] for q in picks)]
    rest.sort(key=lambda p: (-(p["you"] + 2 * p["question"]), p["k"]))
    for p in rest:
        if len(picks) >= n:
            break
        if p["you"] or p["question"]:
            picks.append({**p, "label": "flash_you"})
    return picks[:n]


# ---------------------------------------------------------------------------
# Building a variant (ffmpeg)
# ---------------------------------------------------------------------------

def build_flash_variant(video_path: str, start: float, end: float, out_path: str) -> str:
    """[start,end] of the Short, then the full Short. Short audio fades at both
    joins so the music bed never clicks. Re-encoded at the house spec."""
    start = max(0.0, start - 0.04)
    dur = max(0.5, end - start)
    fade = 0.04
    fc = (f"[0:v]trim=start={start:.3f}:duration={dur:.3f},setpts=PTS-STARTPTS[fv];"
          f"[0:a]atrim=start={start:.3f}:duration={dur:.3f},asetpts=PTS-STARTPTS,"
          f"afade=t=in:d={fade},afade=t=out:st={dur - fade:.3f}:d={fade}[fa];"
          f"[0:a]afade=t=in:d={fade}[ma];"
          f"[fv][fa][0:v][ma]concat=n=2:v=1:a=1[v][a]")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", video_path, "-filter_complex", fc,
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg: {r.stderr[-300:]}")
    return out_path


def gate_variant(path: str, ctx: dict[str, Any]) -> list[str]:
    """Run the Short's own checks on a variant. Returns hold reasons ([] = clean)."""
    import final_qa
    import polish_gate
    try:
        _, qa, warns = final_qa.finish(path, "short")
        qa_all = dict(qa)
        qa_all.update(polish_gate.measure_defects(path))
        holds, _ = polish_gate.assess(qa_all, warns, {**ctx, "repeat_of": None})
        if float(qa.get("duration") or 0) > MAX_SECONDS:
            holds.append(f"variant runs {qa.get('duration'):.1f} s (over {MAX_SECONDS:.0f} s)")
        return holds
    except Exception as exc:  # noqa: BLE001  (a gate that can't run never waves a video through)
        return [f"variant check could not run: {exc}"]


# ---------------------------------------------------------------------------
# State (Upstash Redis)
# ---------------------------------------------------------------------------

def _redis() -> tuple[str, str] | None:
    url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
    tok = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    return (url, tok) if url and tok else None


def load_tests(channel: str) -> list[dict[str, Any]] | None:
    """The channel's tests; None when the store can't be read (callers then
    must not write, or they'd wipe the running tests)."""
    cfg = _redis()
    if not cfg:
        return None
    try:
        r = requests.post(cfg[0], headers={"Authorization": f"Bearer {cfg[1]}"},
                          json=["GET", f"trial_reels:{channel}"], timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        raw = r.json().get("result")
        data = json.loads(raw) if raw else []
        return data if isinstance(data, list) else None
    except Exception as exc:  # noqa: BLE001
        print(f"[trial_reels] state read failed: {type(exc).__name__}")
        return None


def save_tests(channel: str, tests: list[dict[str, Any]]) -> bool:
    cfg = _redis()
    if not cfg:
        print("[trial_reels] no Upstash Redis configured: state not saved")
        return False
    try:
        r = requests.post(cfg[0], headers={"Authorization": f"Bearer {cfg[1]}"},
                          json=["SET", f"trial_reels:{channel}", json.dumps(tests[-60:])],
                          timeout=REQUEST_TIMEOUT)
        return r.ok
    except Exception as exc:  # noqa: BLE001
        print(f"[trial_reels] state write failed: {type(exc).__name__}")
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def _discord(msg: str) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        return
    try:
        requests.post(url, json={"embeds": [{"title": "🧪 Trial Reels", "description": msg[:3900],
                                             "color": 0x8A2BE2}]}, timeout=REQUEST_TIMEOUT)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# 1–3: launch a test from the pipeline
# ---------------------------------------------------------------------------

def launch(channel: str, video_path: str, words: list[dict[str, Any]], caption_text: str,
           title: str, ctx: dict[str, Any], youtube_id: str = "") -> dict[str, Any]:
    """Called by pipeline.py in place of the plain Instagram cross-post.

    Returns {"instagram_ok": bool, "trial": "running"|"unavailable"|"off", ...}.
    Never raises.
    """
    import upload_instagram as ig
    cfg = settings(channel)
    result: dict[str, Any] = {"instagram_ok": False, "trial": "off"}
    if not cfg["enabled"]:
        return result
    now = _now()
    test: dict[str, Any] = {"id": now.strftime("%Y%m%d%H%M%S"), "channel": channel, "title": title,
                            "youtube_id": youtube_id, "caption": caption_text,
                            "graduation": cfg["graduation"], "created": _iso(now), "arms": [],
                            "status": "running"}
    # control first: it also tells us whether this account can post trials at all
    try:
        posted = ig.publish_reel(channel, caption_text, video_path=video_path, trial=cfg["graduation"])
    except ig.TrialUnavailable as exc:
        print(f"[trial_reels] Instagram refused a trial ({exc}); posting a normal Reel instead")
        try:
            ig.publish_reel(channel, caption_text, video_path=video_path)
            result["instagram_ok"] = True
        except Exception as exc2:  # noqa: BLE001
            print(f"[trial_reels] normal Reel failed too: {exc2}")
        result["trial"] = "unavailable"
        _discord(f"**{channel.upper()}**: Instagram won't take Trial Reels from this account yet "
                 f"({str(exc)[:160]}). Posted the Short as a normal Reel. Trials stay switched on and "
                 "start working once the account qualifies.")
        return result
    except Exception as exc:  # noqa: BLE001
        print(f"[trial_reels] control post failed: {exc}")
        return result
    result.update(instagram_ok=True, trial="running")
    test["arms"].append({"label": "control", "status": "posted", "posted_at": _iso(now), **posted})

    # variants: cut, gate, host until their slot
    for n, line in enumerate(pick_flash_lines(words, cfg["variants"]), start=1):
        arm: dict[str, Any] = {"label": line["label"], "line": line["text"],
                               "due": _iso(now + timedelta(hours=SPACING_HOURS * n))}
        tmp = Path(tempfile.mkdtemp(prefix="trial_"))
        out = str(tmp / f"{Path(video_path).stem}.{line['label']}.mp4")
        try:
            build_flash_variant(video_path, line["start"], line["cut_end"], out)
            holds = gate_variant(out, ctx)
            if holds:
                arm.update(status="dropped", why=holds)
            else:
                arm.update(status="queued", url=ig.host_video(out, ttl_days=SPACING_HOURS * n // 24 + 2))
        except Exception as exc:  # noqa: BLE001
            arm.update(status="dropped", why=[str(exc)[:200]])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print(f"[trial_reels] arm {line['label']}: {arm['status']} {arm.get('why') or ''}")
        test["arms"].append(arm)

    tests = load_tests(channel)
    if tests is None:
        # Can't record the test: don't leave variants waiting with no one to post them.
        for a in test["arms"]:
            if a.get("status") == "queued":
                ig.unhost_video(a.pop("url", ""))
                a.update(status="dropped", why=["trial state store unavailable"])
    else:
        tests.append(test)
        save_tests(channel, tests)
    queued = [a for a in test["arms"] if a["status"] == "queued"]
    result["trial_arms"] = 1 + len(queued)
    _discord(f"**{channel.upper()}** trial started: {title[:80]}\n"
             f"Control posted: {posted.get('permalink') or posted.get('media_id')}\n"
             + "\n".join(f"{a['label']}: “{a['line'][:70]}” posts {a['due'][:16].replace('T', ' ')} UTC"
                         for a in queued)
             + "".join(f"\n{a['label']} dropped: {'; '.join(a['why'])[:140]}"
                       for a in test["arms"] if a["status"] == "dropped"))
    return result


# ---------------------------------------------------------------------------
# 3: post variants whose slot came
# ---------------------------------------------------------------------------

def post_due(channel: str, now: datetime | None = None) -> int:
    import upload_instagram as ig
    now = now or _now()
    tests = load_tests(channel)
    if not tests:
        return 0
    posted = 0
    for t in tests:
        for a in t.get("arms", []):
            if a.get("status") != "queued" or datetime.fromisoformat(a["due"]) > now:
                continue
            try:
                info = ig.publish_reel(channel, t["caption"], video_url=a["url"], trial=t.get("graduation", "MANUAL"))
                a.update(status="posted", posted_at=_iso(now), **info)
                posted += 1
            except Exception as exc:  # noqa: BLE001
                a["tries"] = int(a.get("tries", 0)) + 1
                if a["tries"] >= 3:
                    a.update(status="dropped", why=[f"posting failed 3 times: {str(exc)[:160]}"])
                print(f"[trial_reels] {channel} {a['label']} post failed: {exc}")
            if a.get("status") in ("posted", "dropped"):
                ig.unhost_video(a.pop("url", ""))
    save_tests(channel, tests)
    return posted


# ---------------------------------------------------------------------------
# 4–5: judge and learn
# ---------------------------------------------------------------------------

def read_insights(media_id: str, token: str) -> dict[str, float]:
    import upload_instagram as ig
    out: dict[str, float] = {}

    def grab(metrics: tuple[str, ...]) -> bool:
        r = requests.get(f"{ig.GRAPH_BASE}/{media_id}/insights",
                         params={"metric": ",".join(metrics), "access_token": token}, timeout=REQUEST_TIMEOUT)
        if not r.ok:
            return False
        for row in r.json().get("data", []):
            vals = row.get("values") or [{}]
            v = row.get("total_value", {}).get("value", vals[0].get("value"))
            if isinstance(v, (int, float)):
                out[row.get("name")] = float(v)
        return True

    if not grab(INSIGHT_METRICS):          # one metric the API doesn't serve fails the batch
        for m in INSIGHT_METRICS:
            grab((m,))
    if "ig_reels_avg_watch_time" in out:   # API reports milliseconds
        out["avg_watch_s"] = round(out["ig_reels_avg_watch_time"] / 1000.0, 2)
    reach = out.get("reach") or 0
    out["share_rate"] = round((out.get("shares", 0) / reach) if reach else 0.0, 4)
    return out


def decide(arms: list[dict[str, Any]]) -> dict[str, Any]:
    """Pick the winner among judged arms (pure, unit-tested)."""
    judged = [a for a in arms if a.get("metrics") and (a["metrics"].get("reach") or 0) >= MIN_REACH
              and a["metrics"].get("avg_watch_s") is not None]
    if len(judged) < 2:
        return {"verdict": "not enough reach", "winner": None}
    ranked = sorted(judged, key=lambda a: (a["metrics"]["avg_watch_s"], a["metrics"]["share_rate"]), reverse=True)
    top, nxt = ranked[0]["metrics"], ranked[1]["metrics"]
    if nxt["avg_watch_s"] and (top["avg_watch_s"] - nxt["avg_watch_s"]) / nxt["avg_watch_s"] < WIN_MARGIN:
        if top["share_rate"] <= nxt["share_rate"]:
            return {"verdict": "too close", "winner": None}
    return {"verdict": "winner", "winner": ranked[0]["label"]}


def collect(channel: str, now: datetime | None = None) -> list[dict[str, Any]]:
    import instagram_token
    now = now or _now()
    tests = load_tests(channel)
    if not tests:
        return []
    token = instagram_token.get_token(channel)
    finished = []
    for t in tests:
        if t.get("status") != "running":
            continue
        for a in t["arms"]:
            if a.get("status") == "posted" and not a.get("metrics") and token and \
                    datetime.fromisoformat(a["posted_at"]) + timedelta(hours=JUDGE_AFTER_HOURS) <= now:
                try:
                    a["metrics"] = read_insights(a["media_id"], token)
                except Exception as exc:  # noqa: BLE001
                    print(f"[trial_reels] insights failed for {a.get('media_id')}: {exc}")
        if any(a.get("status") == "queued" or (a.get("status") == "posted" and not a.get("metrics"))
               for a in t["arms"]):
            continue
        t.update(status="done", judged=_iso(now), **decide(t["arms"]))
        finished.append(t)
        _report(t)
    save_tests(channel, tests)
    return finished


def _report(t: dict[str, Any]) -> None:
    row = {k: t.get(k) for k in ("id", "channel", "title", "youtube_id", "created", "judged", "verdict", "winner")}
    row["arms"] = [{k: a.get(k) for k in ("label", "line", "permalink", "media_id", "status", "metrics", "why")}
                   for a in t["arms"]]
    with LOG_PATH.open("a") as fh:
        fh.write(json.dumps(row) + "\n")
    lines = [f"**{t['channel'].upper()}** trial judged: {t['title'][:80]}"]
    for a in t["arms"]:
        m = a.get("metrics") or {}
        lines.append(f"{'🏆 ' if a['label'] == t.get('winner') else ''}{a['label']}: "
                     + (f"{m.get('avg_watch_s', '?')} s avg watch, reach {int(m.get('reach', 0))}, "
                        f"shares {int(m.get('shares', 0))}" if m else a.get("status", "")))
    if t.get("winner"):
        win = next(a for a in t["arms"] if a["label"] == t["winner"])
        if t.get("graduation") == "MANUAL":
            lines.append(f"Open the winner and tap **Share to everyone**: {win.get('permalink') or win.get('media_id')}")
        else:
            lines.append("Graduation is automatic (SS_PERFORMANCE): Instagram shares it if it held up.")
    else:
        lines.append(f"No winner ({t.get('verdict')}). Nothing to share; the lesson still counts.")
    _discord("\n".join(lines))


def tally(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Per channel and arm type: tests entered and tests won (pure)."""
    out: dict[str, dict[str, int]] = {}
    for r in rows:
        for a in r.get("arms", []):
            if a.get("status") != "posted":
                continue
            key = f"{r.get('channel')}:{a.get('label')}"
            d = out.setdefault(key, {"entered": 0, "won": 0})
            d["entered"] += 1
            d["won"] += int(a.get("label") == r.get("winner"))
    return out


def write_doc() -> None:
    rows = []
    if LOG_PATH.exists():
        rows = [json.loads(ln) for ln in LOG_PATH.read_text().splitlines() if ln.strip()]
    t = tally(rows)
    out = ["# Trial Reels results", "",
           "Generated by `youtube/trial_reels.py --collect`. Don't edit by hand; the rules are in "
           "`youtube/trial_reels.py` and CLAUDE.md.", "",
           "## Which opening wins", "",
           "| Channel | Opening | Tests | Wins | Win rate |", "|---|---|---|---|---|"]
    for key in sorted(t):
        ch, label = key.split(":", 1)
        d = t[key]
        rate = f"{100 * d['won'] / d['entered']:.0f} %" if d["entered"] else "n/a"
        out.append(f"| {ch} | {label} | {d['entered']} | {d['won']} | {rate} |")
    out += ["", "An opening that wins 60 % or more of at least 5 tests is a candidate to become the "
            "default opening for that channel's Shorts (the owner decides).", "",
            "## Tests (newest first)", ""]
    for r in reversed(rows[-40:]):
        out.append(f"- {r.get('judged', '')[:10]} **{r.get('channel')}** {r.get('title', '')[:70]}: "
                   f"{r.get('winner') or r.get('verdict')}")
        for a in r.get("arms", []):
            m = a.get("metrics") or {}
            line = f" “{a['line'][:60]}”" if a.get("line") else ""
            out.append(f"  - {a.get('label')}{line}: "
                       + (f"{m.get('avg_watch_s', '?')} s watch, reach {int(m.get('reach', 0))}, "
                          f"share rate {m.get('share_rate', 0)}" if m else str(a.get("status"))))
    DOC_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOC_PATH.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Instagram Trial Reels lane")
    p.add_argument("--post-due", action="store_true")
    p.add_argument("--collect", action="store_true")
    p.add_argument("--channels", default=",".join(CHANNELS))
    a = p.parse_args()
    for ch in [c.strip() for c in a.channels.split(",") if c.strip()]:
        if not settings(ch)["enabled"]:
            continue
        if a.post_due:
            print(f"[trial_reels] {ch}: posted {post_due(ch)} due arm(s)")
        if a.collect:
            print(f"[trial_reels] {ch}: judged {len(collect(ch))} test(s)")
    if a.collect:
        write_doc()
