"""
youtube/pipeline.py
Master orchestrator for the NDCH SIDEHUSTLE ENGINE YouTube automation.

Usage:
    python pipeline.py --channel finance
    python pipeline.py --channel tech
    python pipeline.py --channel luxury
"""

import argparse
import json
import os
import random
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import yaml

# ---------------------------------------------------------------------------
# Module imports (each can be imported independently)
# ---------------------------------------------------------------------------
from analytics_loop import get_analytics_summary
from fetch_footage import extract_keywords, fetch_footage
from generate_ai_footage import generate_ai_footage
from generate_script import generate_script
from generate_video import generate_video
from generate_voice import fallback_reason, generate_voice, planned_voice, voice_provider
from research import research_topic
from upload_instagram import upload_to_instagram
from upload_tiktok import upload_to_tiktok
from yt_metadata import hook_card_text
from upload_youtube import upload_video, token_channel, scheduled_publish_time, keyword_filename
from rotation import upload_channel_for
import variety
import handmade_scripts
from media_quality import generate_music_bed

# Finance publish-pacing mission (2026-08-29): sys.path already has
# youtube/ on it (this file's own directory) but not youtube/v2/ — added
# here, lazily, only for the queue check, so nothing about the rest of
# this legacy pipeline needs to import from v2/ to run.
import sys as _sys
from pathlib import Path as _Path

_V2_DIR = str(_Path(__file__).parent / "v2")
if _V2_DIR not in _sys.path:
    _sys.path.insert(0, _V2_DIR)

PIPELINE_LOG = Path(__file__).parent.parent / "pipeline_log.jsonl"
PENDING_AB_TESTS = Path(__file__).parent.parent / "pending_ab_tests.json"
TEMP_DIR = Path(__file__).parent.parent / "temp"
CHANNELS_DIR = Path(__file__).parent / "channels"
HOOKS_DIR = Path(__file__).parent / "hooks"
AFFILIATES_DIR = Path(__file__).parent / "affiliates"

# Topic selection probabilities (must sum to ≤ 1.0; remainder = seed topics)
RECENT_FOOTAGE_VIDEOS = 40  # stock clips used in the last N uploads are not reused
ANALYTICS_BIAS = 0.60   # 60%: use proven analytics winners
TRENDING_BIAS = 0.25    # 25%: use live trending topics
# remaining 15%: random seed topic

REQUEST_TIMEOUT = 10


# ---------------------------------------------------------------------------
# Discord notifications
# ---------------------------------------------------------------------------

# The run in progress, so a failure can be logged with how far it got.
_ACTIVE_RUN: dict[str, Any] | None = None
_LAST_FAILED_STEP: str | None = None
_STEP_FAILED = re.compile(r"Step\s+(\w+)\s+FAILED\s+\(([^)]*)\)")


def failure_row(entry: dict[str, Any] | None, exc: BaseException, step: str | None) -> dict[str, Any] | None:
    """The log row for a run that raised, or None when nothing should be written.

    Readers (variety, daily_guard, the dashboard) only count status
    "success", so a "failed" row never blocks a retry; it records which
    step broke and why. A run that already uploaded (it has a video id) is
    logged as "success" with the error, because the video shipped and the
    daily guard must not post the channel twice.
    """
    if not entry or entry.get("status") == "success":
        return None
    row = dict(entry)
    row["error"] = f"{type(exc).__name__}: {exc}"[:500]
    if step:
        row["failed_step"] = step
    row["status"] = "success" if row.get("youtube_video_id") else "failed"
    return row


def _log_failure(exc: BaseException) -> None:
    try:
        row = failure_row(_ACTIVE_RUN, exc, _LAST_FAILED_STEP)
        if row:
            with PIPELINE_LOG.open("a") as fh:
                fh.write(json.dumps(row) + "\n")
    except Exception as log_exc:  # noqa: BLE001
        print(f"[pipeline] Could not log the failure (non-fatal): {log_exc}")


def _send_discord(message: str, is_error: bool = False) -> None:
    """Post a message to Discord via webhook. Non-fatal."""
    global _LAST_FAILED_STEP
    if is_error:
        m = _STEP_FAILED.search(message)
        if m:
            _LAST_FAILED_STEP = f"{m.group(1)} {m.group(2)}".strip()
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return
    color = 0xFF0000 if is_error else 0x00FF88
    icon = "🚨" if is_error else "✅"
    payload = {
        "embeds": [{"title": f"{icon} Pipeline", "description": message, "color": color}]
    }
    try:
        requests.post(webhook_url, json=payload, timeout=REQUEST_TIMEOUT)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Step helpers
# ---------------------------------------------------------------------------

def _load_channel_config(channel: str) -> dict[str, Any]:
    path = CHANNELS_DIR / f"{channel}.yaml"
    with path.open() as f:
        cfg = yaml.safe_load(f)
    # Override voice_id from env if available
    env_voice = os.environ.get(f"ELEVENLABS_VOICE_ID_{channel.upper()}", "").strip()
    if env_voice:
        cfg["voice_id"] = env_voice
    return cfg


def review_sheet(video: str, channel: str, every: float = 2.0) -> str | None:
    """One picture of the finished Short, a frame every 2 s plus its first half second.
    The workflow keeps it with the log, so the look can be checked before it goes public."""
    import subprocess
    out = Path(__file__).resolve().parent.parent / "temp" / "review" / f"{channel}.jpg"
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf",
                        f"select='eq(n,0)+eq(n,12)+not(mod(n-45,{int(every * 30)}))',scale=270:-2,tile=8x4",
                        "-fps_mode", "vfr", "-frames:v", "1", "-q:v", "4", str(out)], check=True, timeout=180)
        return str(out)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] No review sheet (non-fatal): {exc}")
        return None


def _publish_delay_minutes() -> int:
    """Minutes between upload and going public (PUBLISH_DELAY_MINUTES, default 120)."""
    try:
        return max(0, int(os.environ.get("PUBLISH_DELAY_MINUTES", "120")))
    except ValueError:
        return 120


def _rename_for_upload(video_path: str, title: str) -> str:
    """Give the final file a keyword name from the title before upload."""
    target = Path(video_path).with_name(keyword_filename(title, fallback=Path(video_path).stem))
    try:
        if target != Path(video_path):
            Path(video_path).replace(target)
        return str(target)
    except OSError as exc:
        print(f"[pipeline] Could not rename video for upload ({exc}); keeping {video_path}")
        return video_path


def _resolve_upload_channel(niche: str) -> tuple[str, dict[str, Any]]:
    """
    Where this niche's Short is posted today (youtube/experiment.yaml), after
    checking that channel's token really posts to that channel.

    Returns (upload_channel, info) where info holds the YouTube channel id and
    title the token is bound to (empty if it could not be checked). Raises
    if the token is bound to a different channel than its name says, so a
    mis-picked brand account can never silently misroute uploads again.
    """
    target = upload_channel_for(niche)
    expected = str(_load_channel_config(target).get("channel_name", "")).strip()
    bound = token_channel(target)
    info: dict[str, Any] = {}
    if bound:
        info = {"youtube_channel_id": bound[0], "youtube_channel_title": bound[1]}
        if expected and bound[1].strip().lower() != expected.lower():
            raise RuntimeError(
                f"YOUTUBE_REFRESH_TOKEN_{target.upper()} posts to '{bound[1]}', not '{expected}'. "
                f"Re-make it with: python youtube/get_refresh_token.py --channel {target} "
                f"and pick '{expected}' at the choose-an-account prompt."
            )
    if target != niche:
        print(f"[pipeline] Rotation: {niche} Short posts to {expected or target} today.")
    return target, info


def _first_sentence(script: str) -> str:
    """First sentence of the narration, for the log (max 200 chars)."""
    text = " ".join((script or "").split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:200]


def _load_hooks(channel: str) -> list[str]:
    path = HOOKS_DIR / f"{channel}_hooks.txt"
    with path.open() as f:
        lines = [line.strip() for line in f if line.strip()]
    return lines


def _load_affiliates(affiliate_file: str) -> list[dict[str, Any]]:
    path = AFFILIATES_DIR / Path(affiliate_file).name
    with path.open() as f:
        data = yaml.safe_load(f)
    return data.get("affiliates", [])


def _select_topic(
    channel: str,
    niche: str,
    seed_topics: list[str],
    history: list[dict[str, Any]] | None = None,
    allow_trending: bool = True,
) -> str:
    """
    Select a topic that hasn't shipped recently (see youtube/variety.py):
      60%  — proven analytics winners, if any aren't on cooldown
      25%  — live trending topics, if any aren't on cooldown
      rest — the channel's topic library (youtube/topics/), least-recent first
    Every path is subject to the same no-repeat cooldown.
    """
    history = history if history is not None else variety.load_history(channel)
    roll = random.random()
    preferred: list[str] = []

    # ── Tier 1: Analytics winners ─────────────────────────────────────────
    if roll < ANALYTICS_BIAS:
        try:
            analytics_path = Path(__file__).parent.parent / f"analytics_{channel}.json"
            if analytics_path.exists():
                with analytics_path.open() as f:
                    summary = json.load(f)
                # top_topics holds winning *keywords* ("rich", "credit"), not
                # full topics. Using them directly would ship one-word topics,
                # so pick library topics that contain a winning keyword.
                winners = [str(k).lower() for k in summary.get("top_topics", []) if str(k).strip()]
                library = variety.load_topic_library(channel, seed_topics)
                preferred = [
                    t for t in library
                    if any(re.search(rf"\b{re.escape(k)}\b", t.lower()) for k in winners)
                ]
        except Exception:  # noqa: BLE001
            preferred = []

    # ── Tier 2: Trending topics ───────────────────────────────────────────
    elif allow_trending and roll < ANALYTICS_BIAS + TRENDING_BIAS:
        try:
            from trending_topics import get_trending_topics
            preferred = list(get_trending_topics(niche, count=5) or [])
        except Exception:  # noqa: BLE001
            preferred = []

    # ── Tier 3: Topic library with cooldown (always available) ───────────
    return variety.select_topic(channel, seed_topics, history, preferred=preferred)


def _cleanup_temp(paths: list[str]) -> None:
    """Delete temporary files after successful upload."""
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass


def _pick_title_arm(upload_channel: str) -> str:
    """'a' or 'b' for this Short, leaning toward the style that has been reaching viewers."""
    try:
        from title_test import choose_arm
        entries = json.loads(PENDING_AB_TESTS.read_text()) if PENDING_AB_TESTS.exists() else []
        arm, share = choose_arm(entries, upload_channel)
        print(f"[pipeline] Title test: b share {share:.0%} on {upload_channel}; using title {arm}")
        return arm
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Title test stats unavailable ({exc}); picking 50/50.")
        return random.choice(["a", "b"])


def _register_pending_ab_test(
    video_id: str,
    title_a: str,
    title_b: str,
    channel: str,
    title_used: str,
    upload_channel: str | None = None,
    public_at: str | None = None,
) -> None:
    """
    Write a pending A/B test entry to pending_ab_tests.json.

    The ab_test_check.yml workflow reads this file every 6 hours and
    evaluates any entries that are 24+ hours old.
    """
    entry: dict[str, Any] = {
        "video_id": video_id,
        "title_a": title_a,
        "title_b": title_b,
        "channel": channel,
        "upload_channel": upload_channel or channel,
        "public_at": public_at,
        "title_used": title_used,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "evaluated": False,
    }

    existing: list[dict[str, Any]] = []
    if PENDING_AB_TESTS.exists():
        try:
            existing = json.loads(PENDING_AB_TESTS.read_text())
        except Exception:  # noqa: BLE001
            existing = []

    # Avoid duplicates (e.g. if pipeline is retried)
    if not any(e["video_id"] == video_id for e in existing):
        existing.append(entry)

    PENDING_AB_TESTS.write_text(json.dumps(existing, indent=2))
    print(f"[pipeline] Registered pending A/B test for video_id={video_id}")


# ---------------------------------------------------------------------------
# Queue-consumption path (Finance publish-pacing mission, 2026-08-29)
# ---------------------------------------------------------------------------

def _run_from_queue(channel: str, entry: dict[str, Any]) -> bool:
    """
    Uploads one already-rendered v2 video (popped from
    youtube/v2/upload_queue.py's queue) instead of generating fresh
    content. Mirrors run_pipeline()'s own Steps 10-16 as closely as
    possible so a queued upload is indistinguishable from a freshly
    generated one in pipeline_log.jsonl / pending_ab_tests.json /
    Discord — only Steps 1-9 (topic/script/voice/footage/video
    generation) are skipped, since this video already exists.

    Duplicate-upload safety (go-live audit, 2026-08-29): the real
    duplicate-publish risk isn't the git-committed queue.json — it's that
    the commit-logs job's push could fail (git race, network blip) AFTER
    a real, successful, public YouTube upload, leaving the repo's queue
    file still showing "pending" for the next scheduled run. Fixing this
    by making the git push retry-proof would still leave a gap; instead
    this reuses youtube/v2/idempotency.py's ALREADY-BUILT, Redis-backed
    UploadIntent reconciliation (the exact mechanism canary.py already
    relies on for the same problem) as the durable source of truth,
    checked BEFORE any upload attempt and persisted synchronously on this
    same runner — independent of whether the later git commit succeeds.
    The queue.json commit remains useful bookkeeping/display, but is no
    longer the only thing standing between a crash and a duplicate post.

    Returns True if the queue entry was consumed this run (uploaded,
    marked failed, held as in-progress, or self-healed from a stale
    "pending" record) — the caller should return immediately either way.
    Returns False only if the queue itself couldn't be read (falls
    through to normal generation).
    """
    from upload_queue import download_queued_asset, mark_failed, mark_uploaded

    from v2.affiliates import strip_affiliate_metadata_for_growth_mode
    from v2.idempotency import (
        begin_upload_attempt,
        complete_upload_attempt,
        compute_content_fingerprint,
        compute_idempotency_key,
        should_attempt_upload,
    )
    from v2.storage import StorageError, get_storage_adapter

    print(f"[pipeline] Queue: found pending entry for {channel} — topic_id={entry.get('topic_id')}")

    # Queue entries are static, already-finished content — the
    # "fingerprint" only needs to be stable per entry across retries, not
    # derived from a live script the way a fresh v2 generation's is.
    fingerprint = compute_content_fingerprint(entry.get("description", ""), entry.get("asset_name", ""))
    idempotency_key = compute_idempotency_key(channel, entry["video_id"], fingerprint)

    try:
        storage = get_storage_adapter()
        reconciliation = should_attempt_upload(storage, idempotency_key)
    except StorageError as exc:
        # Can't verify prior state -> must not risk a blind re-upload.
        # Marked failed (not left pending) so this run doesn't loop on it
        # and a human can requeue once Redis is reachable again.
        print(f"[pipeline] Queue: cannot verify prior upload state ({exc}) — refusing to proceed without it.")
        mark_failed(entry, f"idempotency check unavailable: {exc}")
        _send_discord(f"[{channel}] Queue check blocked (idempotency store unreachable) for topic_id={entry.get('topic_id')}: {exc}", is_error=True)
        return True

    if reconciliation.decision == "skip_already_succeeded":
        # A prior attempt truly succeeded (Redis says so, durably) even
        # though the git-tracked queue still shows "pending" — the commit
        # that should have recorded this must have failed. Self-heal the
        # bookkeeping and stop; do NOT re-upload, and do NOT consume
        # another entry in this same run (keeps one-per-day pacing exact).
        existing_video_id = reconciliation.existing_intent.youtube_video_id if reconciliation.existing_intent else None
        print(f"[pipeline] Queue: {reconciliation.reason}")
        if existing_video_id:
            mark_uploaded(entry, existing_video_id)
        _send_discord(f"[{channel}] Queue self-healed a stale pending entry for topic_id={entry.get('topic_id')} (already uploaded as {existing_video_id}) — no new upload performed.")
        return True

    if reconciliation.decision == "hold_in_progress":
        print(f"[pipeline] Queue: {reconciliation.reason}")
        return True

    video_path = None
    intent = begin_upload_attempt(storage, entry["video_id"], idempotency_key, channel, prior_intent=reconciliation.existing_intent)
    try:
        video_path = download_queued_asset(entry, TEMP_DIR / "queue_download")
        print(f"[pipeline] Queue: downloaded {video_path}")

        title_choice = _pick_title_arm(channel)
        chosen_title = entry["title_a"] if title_choice == "a" else entry["title_b"]

        # Defense in depth (matches canary.py's own established pattern):
        # strip any URL/affiliate-CTA-shaped text regardless of source,
        # even though this queue's current entries were confirmed clean
        # on manual audit.
        stripped = strip_affiliate_metadata_for_growth_mode({
            "title": chosen_title, "description": entry.get("description", ""), "tags": list(entry.get("tags", [])),
        })

        upload_channel, bound = _resolve_upload_channel(channel)
        public_at = scheduled_publish_time(_publish_delay_minutes())
        video_path = _rename_for_upload(video_path, stripped["title"])
        video_id = upload_video(
            video_path=video_path,
            title=stripped["title"],
            description=stripped["description"],
            tags=stripped["tags"],
            channel=upload_channel,
            category_id=str(_load_channel_config(channel).get("youtube_category_id") or "") or None,
            publish_at=public_at,
            notify_subscribers=(upload_channel == channel),
        )
        print(f"[pipeline] Queue: YouTube video_id={video_id}")
        complete_upload_attempt(storage, intent, succeeded=True, youtube_video_id=video_id)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: upload failed for topic_id={entry.get('topic_id')}: {exc}")
        complete_upload_attempt(storage, intent, succeeded=False, error=str(exc))
        mark_failed(entry, str(exc))
        _send_discord(f"[{channel}] Queued upload FAILED for topic_id={entry.get('topic_id')}: {exc}", is_error=True)
        if video_path:
            _cleanup_temp([video_path])
        return True

    # From here on, the upload has genuinely, durably succeeded
    # (complete_upload_attempt already persisted that to Redis) — nothing
    # below may mark this entry failed, even if it raises.
    log_entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "channel": channel,
        "upload_channel": upload_channel,
        **bound,
        "status": "success",
        "source": "v2_queue",
        "topic": entry.get("topic_id"),
        "title_a": entry["title_a"],
        "title_b": entry["title_b"],
        "youtube_video_id": video_id,
        "title_used": title_choice,
    }

    try:
        tiktok_ok = upload_to_tiktok(video_path=video_path, description=entry.get("description", chosen_title), channel=upload_channel)
        log_entry["tiktok_ok"] = tiktok_ok
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: TikTok upload failed (non-fatal): {exc}")
        log_entry["tiktok_ok"] = False

    try:
        ig_ok = upload_to_instagram(video_path=video_path, caption=entry.get("description", chosen_title), channel=upload_channel, title=chosen_title)
        log_entry["instagram_ok"] = ig_ok
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: Instagram upload failed (non-fatal): {exc}")
        log_entry["instagram_ok"] = False

    try:
        with PIPELINE_LOG.open("a") as fh:
            fh.write(json.dumps(log_entry) + "\n")
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: writing pipeline_log.jsonl failed (non-fatal, video already live): {exc}")

    try:
        from kv_sync import push_pipeline_run
        push_pipeline_run(log_entry)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: KV sync failed (non-fatal): {exc}")

    try:
        _register_pending_ab_test(
            video_id=video_id, title_a=entry["title_a"], title_b=entry["title_b"],
            channel=channel, title_used=title_choice, upload_channel=upload_channel, public_at=public_at,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: registering A/B test failed (non-fatal, video already live): {exc}")

    try:
        mark_uploaded(entry, video_id)
    except Exception as exc:  # noqa: BLE001
        # The Redis UploadIntent already durably recorded success — this
        # local/git-tracked bookkeeping write failing does NOT create
        # duplicate-upload risk, only a display lag until the next
        # self-heal (the "skip_already_succeeded" branch above) fixes it.
        print(f"[pipeline] Queue: marking queue entry uploaded failed (non-fatal, Redis already has the durable record): {exc}")

    _send_discord(
        f"**[{channel.upper()}]** Queued video uploaded ✅ (topic={entry.get('topic_id')})\n"
        f"Title: {stripped['title'][:80]}\n"
        f"YouTube: https://youtu.be/{video_id}\n"
        f"TikTok: {'✅' if log_entry.get('tiktok_ok') else '⏭️ skipped'} | "
        f"Instagram: {'✅' if log_entry.get('instagram_ok') else '⏭️ skipped'}"
    )
    if video_path:
        _cleanup_temp([video_path])
    return True


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_pipeline(channel: str) -> None:
    """
    Full automation pipeline for one channel.

    Queue check (Finance publish-pacing mission, 2026-08-29): before doing
    any generation work, checks youtube/v2/config/upload_queue.json for a
    pending, already-rendered v2 video for this channel. If one exists,
    uploads that instead — one per run, since the daily cron only fires
    once a day — and returns early. An empty/exhausted queue is a no-op
    here; every existing generate-fresh-content caller/behavior below is
    completely unaffected.

    Steps:
        1.  Load channel config
        2.  Load analytics summary (bias topics)
        3.  Select topic (analytics → trending → seed)
        3b. Research topic with Perplexity AI (non-fatal)
        4.  Select random hook
        5.  Load affiliates
        6.  Generate script (Claude, value-first, grounded in research)
        7.  Generate voice (ElevenLabs Turbo v2.5, per-channel settings)
        8.  Generate AI footage with Kling (non-fatal, falls back to stock)
        8b. Fetch stock footage if AI footage unavailable
        9.  Generate video
        10. Upload to YouTube → get video_id
        11. Cross-post to TikTok (non-fatal)
        12. Cross-post to Instagram (non-fatal)
        13. Log to pipeline_log.jsonl
        14. Register pending A/B test in pending_ab_tests.json
        15. Send Discord success notification
        16. Clean up temp files
    """
    try:
        from upload_queue import channel_has_v2_queue_history, pop_next_queued_video
        queued_entry = pop_next_queued_video(channel)
        v2_managed = channel_has_v2_queue_history(channel)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue check failed (non-fatal, falling through to generation): {exc}")
        queued_entry = None
        v2_managed = False

    if queued_entry is not None:
        _run_from_queue(channel, queued_entry)
        return

    if v2_managed:
        # Queue-exhaustion policy (updated 2026-10-09): the 2026-08-29
        # go-live audit made an empty queue a hard stop for v2-managed
        # channels. In practice the queue ran dry on 2026-09-06 with no new
        # v2 renders behind it, and Finance published nothing for a month.
        # Default is now: v2 videos publish first whenever any are queued,
        # and an empty queue falls back to the previous (legacy) format so
        # the channel keeps moving. To restore the strict hold for a
        # channel, add it to the V2_STRICT_CHANNELS env var
        # (comma-separated, e.g. "finance").
        strict = {c.strip().lower() for c in os.environ.get("V2_STRICT_CHANNELS", "").split(",") if c.strip()}
        if channel.lower() in strict:
            print(f"[pipeline] Queue for {channel} is empty/exhausted, and {channel} is in V2_STRICT_CHANNELS — "
                  f"exiting without publishing (NOT falling back to the legacy generator).")
            _send_discord(f"[{channel}] v2 upload queue is empty — nothing published today (strict mode). Add approved videos to youtube/v2/config/upload_queue.json or remove {channel} from V2_STRICT_CHANNELS to resume.")
            return
        print(f"[pipeline] Queue for {channel} is empty/exhausted — falling back to the legacy generator so the channel keeps publishing.")

    temp_files: list[str] = []
    log_entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "channel": channel,
        "status": "started",
    }
    if v2_managed:
        log_entry["topic_fallback"] = True  # the v2 queue was empty; reached only on the fallback path
    global _ACTIVE_RUN
    _ACTIVE_RUN = log_entry

    print(f"\n{'='*60}")
    print(f"  NDCH PIPELINE — Channel: {channel.upper()}")
    print(f"  {log_entry['timestamp']}")
    print(f"{'='*60}\n")

    # ── Step 1: Load config ───────────────────────────────────────────────
    try:
        cfg = _load_channel_config(channel)
        print(f"[pipeline] Channel: {cfg.get('channel_name')}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 1 FAILED (load config): {exc}", is_error=True)
        raise

    # ── Step 1b: Where this Short posts today + token check ──────────────
    # Runs before any paid generation, so a wrong token costs nothing.
    try:
        upload_channel, bound = _resolve_upload_channel(channel)
        log_entry["upload_channel"] = upload_channel
        log_entry.update(bound)
    except Exception as exc:
        _send_discord(f"[{channel}] Step 1b FAILED (upload channel check): {exc}", is_error=True)
        raise

    # ── Step 2: Load analytics ────────────────────────────────────────────
    try:
        analytics = get_analytics_summary(channel)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Analytics unavailable: {exc} — using seed topics.")
        analytics = {"top_topics": [], "avg_ctr": 0.0, "avg_view_duration": 0.0, "top_video_titles": []}

    # ── Step 2b: Script written by hand in ChatGPT for today? ────────────
    # (youtube/handmade_scripts.py: used when the OpenAI API can't be.)
    try:
        handmade = handmade_scripts.load_for_today(channel)
    except Exception as exc:
        _send_discord(f"[{channel}] Hand-written script is unusable: {exc}", is_error=True)
        raise
    if handmade:
        print(f"[pipeline] Using today's hand-written script for {channel} (no OpenAI call).")
        log_entry["script_source"] = "chatgpt_by_hand"

    # ── Step 3: Select topic ──────────────────────────────────────────────
    seed_topics = cfg.get("topics_seed", ["general tips"])
    niche = cfg.get("niche", channel)
    history = variety.load_history(channel)
    topic = handmade["topic"] if handmade else _select_topic(
        channel, niche, seed_topics, history,
        allow_trending=cfg.get("use_trending_topics", True),
    )
    print(f"[pipeline] Topic: {topic}")
    log_entry["topic"] = topic

    # ── Step 3a: Pick a video format (rotates; never the last two) ────────
    format_style = (handmade or {}).get("video_format_style") or variety.select_format(history)
    log_entry["video_format_style"] = format_style
    allowed_words = variety.title_words_allowed_now(cfg.get("title_words_allowed") or [], history)
    cfg["_title_words_allowed_now"] = allowed_words
    log_entry["title_words_allowed"] = allowed_words
    style_guidance = variety.build_style_guidance(
        format_style, history, point_of_view=str(cfg.get("point_of_view") or ""),
        allowed_title_words=allowed_words,
    )
    print(f"[pipeline] Format: {format_style}")

    # ── Step 3b: Research topic (non-fatal) ───────────────────────────────
    research_brief = ""
    try:
        if not handmade:
            print("[pipeline] Researching topic with Perplexity…")
            research_brief = research_topic(topic, niche)
            if research_brief:
                print(f"[pipeline] Research brief ready ({len(research_brief)} chars)")
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Research step failed (non-fatal): {exc}")

    # ── Step 4: Select hook ───────────────────────────────────────────────
    try:
        hooks = _load_hooks(channel)
        # Style example only (hook_mode="inspiration"); "" when no hook fits the topic.
        hook = variety.select_hook(hooks, history, topic=topic, fallback=False)
        print(f"[pipeline] Hook reference: {hook[:80] or '(none fits this topic)'}…")
        log_entry["hook"] = hook
    except Exception as exc:
        _send_discord(f"[{channel}] Step 4 FAILED (load hooks): {exc}", is_error=True)
        raise

    # ── Step 5: Load affiliates ───────────────────────────────────────────
    try:
        affiliates = _load_affiliates(cfg.get("affiliate_file", ""))
    except Exception as exc:
        _send_discord(f"[{channel}] Step 5 FAILED (load affiliates): {exc}", is_error=True)
        raise

    # ── Step 6: Generate script ───────────────────────────────────────────
    try:
        if handmade:
            script_data = handmade_scripts.as_script_data(handmade)
        else:
            print("[pipeline] Generating script…")
            script_data = generate_script(
                cfg, hook, topic, affiliates, research_brief=research_brief,
                style_guidance=style_guidance, hook_mode="inspiration",
            )
        print(f"[pipeline] Script generated ({script_data.get('word_count', 0)} words)")
        log_entry["title_a"] = script_data.get("title_a")
        log_entry["title_b"] = script_data.get("title_b")
        # What the video actually says first (the "hook" field is only the style example).
        log_entry["opening_line"] = _first_sentence(script_data.get("script", ""))
        # Finance open-loop test: which structure wrote it (None = handmade script).
        log_entry["script_structure"] = script_data.get("script_structure")
        log_entry["script"] = " ".join(str(script_data.get("script", "")).split())
    except Exception as exc:
        _send_discord(f"[{channel}] Step 6 FAILED (generate script): {exc}", is_error=True)
        raise

    # ── Step 7: Generate voice ────────────────────────────────────────────
    try:
        print("[pipeline] Generating voice…")
        voice_plan = planned_voice(cfg)
        if cfg.get("free_voice_alternate"):
            log_entry["voice_plan"] = voice_plan   # the voice test; voice_provider says what was used
        voice_path = str(TEMP_DIR / f"{channel}_voice_{datetime.now().strftime('%H%M%S')}.mp3")
        voice_path = generate_voice(
            script=script_data["script"],
            voice_id=cfg.get("voice_id", "") if os.environ.get("VOICE_MODE", "premium") == "premium" else "",
            output_path=voice_path,
            channel=channel,
            prefer_free=voice_plan == "kokoro",
        )
        temp_files.extend([voice_path, voice_path + ".words.json"])
        log_entry["voice_provider"] = voice_provider(voice_path)
        print(f"[pipeline] Voice: {voice_path} ({log_entry['voice_provider']})")
        if fallback_reason():
            _send_discord(f"[{channel}] Free voice used, ElevenLabs unavailable: {fallback_reason()}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 7 FAILED (generate voice): {exc}", is_error=True)
        raise

    # ── Step 8: Generate AI footage (Kling) — falls back to stock ────────
    footage_paths: list[str] = []
    try:
        print("[pipeline] Generating AI footage with Kling…")
        video_format = script_data.get("video_format", "short")
        footage_paths = generate_ai_footage(
            script=script_data["script"],
            niche=niche,
            output_dir=str(TEMP_DIR),
            count=6,
            video_format=video_format,
        )
        if footage_paths:
            temp_files.extend(footage_paths)
            print(f"[pipeline] AI footage: {len(footage_paths)} clips")
            log_entry["footage_source"] = "ai"
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] AI footage failed (non-fatal): {exc}")
        footage_paths = []

    # ── Step 8b: Stock footage fallback ──────────────────────────────────
    if not footage_paths:
        try:
            print("[pipeline] Falling back to stock footage…")
            keywords = extract_keywords(script_data["script"], topic=topic, niche=channel)
            if not keywords:
                keywords = topic.split()[:3]
            # Clips used in this channel's last RECENT_FOOTAGE_VIDEOS uploads are
            # skipped so the same stock shots don't keep reappearing.
            recent_ids: set[str] = set()
            for past in history[:RECENT_FOOTAGE_VIDEOS]:
                for rec in past.get("footage") or []:
                    if isinstance(rec, dict) and rec.get("id"):
                        recent_ids.add(str(rec["id"]))
            broll = [q for q in (script_data.get("broll_queries") or []) if isinstance(q, str)][:12]
            footage_records: list[dict[str, Any]] = []
            footage_paths = fetch_footage(
                keywords, count=14, topic="" if len(broll) >= 7 else topic,
                priority_queries=broll,
                exclude_ids=recent_ids,
                records_out=footage_records,
            )
            log_entry["footage"] = footage_records
            log_entry["footage_source"] = "stock"
            temp_files.extend(footage_paths)
            print(f"[pipeline] Stock footage clips: {len(footage_paths)}")
        except Exception as exc:
            _send_discord(f"[{channel}] Step 8b FAILED (fetch footage): {exc}", is_error=True)
            raise

    # ── Step 8c: Music bed (non-fatal; renders without it on failure) ─────
    music_path = None
    try:
        music_path = generate_music_bed(channel, str(TEMP_DIR / f"{channel}_music_{datetime.now().strftime('%H%M%S')}.mp3"))
        if music_path:
            temp_files.append(music_path)     # only the plain renderer needs the file
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Music bed failed (non-fatal): {exc}")

    # ── Step 9: Generate video ────────────────────────────────────────────
    # The title is picked first so the hook card can fall back to it.
    title_choice = _pick_title_arm(upload_channel)
    chosen_title = script_data["title_a"] if title_choice == "a" else script_data["title_b"]
    hook_text = hook_card_text(script_data.get("on_screen_hook"), chosen_title)
    log_entry["on_screen_hook"] = hook_text
    # Opening test (from Dec 24, 2026): the moving 3D object, or the first shot under the
    # headline. `render.opening` in the log says which one ran.
    render_info: dict[str, Any] = {}
    hero = None
    from heroes import object_day, pick
    if object_day(datetime.now(timezone.utc).date()):
        hero = pick(channel, hook_text, chosen_title, topic)
    try:
        print("[pipeline] Generating video…")
        video_filename = f"{channel}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
        video_path = str(TEMP_DIR / video_filename)
        video_path = generate_video(
            footage_paths=footage_paths,
            voice_path=voice_path,
            script=script_data["script"],
            channel_config=cfg,
            output_path=video_path,
            hook_text=hook_text,
            music_path=music_path,
            channel=channel,
            hero=hero,
            seed=datetime.now(timezone.utc).toordinal(),
            info=render_info,
        )
        log_entry["render"] = render_info
        temp_files.append(video_path)
        print(f"[pipeline] Video: {video_path}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 9 FAILED (generate video): {exc}", is_error=True)
        raise

    # ── Step 9b: Loudness + final check (blocks a broken file) ────────────
    try:
        from final_qa import finish as final_check
        video_path, qa, qa_warnings = final_check(video_path, "short")
        log_entry["qa"] = {k: qa.get(k) for k in ("duration", "integrated_lufs", "true_peak", "opening_motion", "first_frame_luma")}
        if qa_warnings:
            log_entry["qa_warnings"] = qa_warnings
            print(f"[pipeline] Final check warnings: {qa_warnings}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 9b FAILED (final check): {exc}", is_error=True)
        raise

    # ── Step 9c: Polish gate (youtube/polish_gate.py) ─────────────────────
    # Nothing goes public unless it is on point: a video that misses a polish
    # check uploads as private with no publish time and waits for review.
    held_reasons: list[str] = []
    try:
        import polish_gate
        qa_all = dict(qa)
        qa_all.update(polish_gate.measure_defects(video_path))
        held_reasons, polish_notes = polish_gate.assess(qa_all, qa_warnings, {
            "word_count": script_data.get("word_count") or len(str(script_data.get("script", "")).split()),
            "clip_count": len(set(footage_paths)),
            "footage_source": log_entry.get("footage_source"),
            "topic_fallback": bool(log_entry.get("topic_fallback")),
            "repeat_of": __import__("channel_catalog").published_before(upload_channel, topic, chosen_title),
            "near_duplicates": __import__("cross_channel").check(
                str(script_data.get("script", "")), str(log_entry.get("opening_line") or "")),
        })
        log_entry["polish"] = {"holds": held_reasons, "notes": polish_notes, "enforced": polish_gate.enforced()}
        print(f"[polish_gate] holds={held_reasons or 'none'} notes={polish_notes or 'none'}")
        if held_reasons and not polish_gate.enforced():
            print("[polish_gate] POLISH_GATE=warn: publishing anyway.")
            held_reasons = []
    except Exception as exc:  # noqa: BLE001
        # A gate that cannot run must not wave a video through.
        held_reasons = [f"polish gate could not run: {exc}"]
        log_entry["polish"] = {"holds": held_reasons, "notes": [], "enforced": True}
    held = bool(held_reasons)
    review_sheet(video_path, channel)

    # ── Step 10: Upload to YouTube ────────────────────────────────────────
    try:
        print("[pipeline] Uploading to YouTube…" + (" (held for review: private, not scheduled)" if held else ""))
        public_at = None if held else scheduled_publish_time(_publish_delay_minutes())
        video_path = _rename_for_upload(video_path, chosen_title)
        temp_files.append(video_path)

        video_id = upload_video(
            video_path=video_path,
            title=chosen_title,
            description=script_data.get("description", ""),
            tags=script_data.get("tags", cfg.get("seo_tags", [])),
            channel=upload_channel,
            privacy_status="private" if held else "public",
            category_id=str(cfg.get("youtube_category_id") or "") or None,
            publish_at=public_at,
            notify_subscribers=(upload_channel == channel),
        )
        print(f"[pipeline] YouTube video_id: {video_id}")
        log_entry["youtube_video_id"] = video_id
        log_entry["title_used"] = title_choice
    except Exception as exc:
        _send_discord(f"[{channel}] Step 10 FAILED (YouTube upload): {exc}", is_error=True)
        raise

    if held:
        # Held for review: no cross-posts, no A/B test; the owner publishes it after review.
        log_entry["status"] = "held_for_review"
        with PIPELINE_LOG.open("a") as fh:
            fh.write(json.dumps(log_entry) + "\n")
        try:
            from kv_sync import push_pipeline_run
            push_pipeline_run(log_entry)
        except Exception as exc:  # noqa: BLE001
            print(f"[pipeline] KV sync failed (non-fatal): {exc}")
        _send_discord(
            f"**[{channel.upper()}]** HELD for review ⏸️ (uploaded private, not scheduled)"
            f"{'' if upload_channel == channel else f' on {upload_channel.upper()} (rotation)'}\n"
            f"Title: {chosen_title[:80]}\n"
            "Why: " + "; ".join(held_reasons) + "\n"
            f"Review: https://studio.youtube.com/video/{video_id}/edit",
            is_error=True,
        )
        _cleanup_temp([voice_path, video_path] + footage_paths)
        print(f"[pipeline] ⏸️ Held for review for channel={channel}: {held_reasons}")
        return

    # ── Step 11: Cross-post to TikTok (non-fatal) ────────────────────────
    try:
        print("[pipeline] Uploading to TikTok…")
        tiktok_ok = upload_to_tiktok(
            video_path=video_path,
            description=script_data.get("description", chosen_title),
            channel=upload_channel,
        )
        log_entry["tiktok_ok"] = tiktok_ok
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] TikTok upload failed (non-fatal): {exc}")
        log_entry["tiktok_ok"] = False

    # ── Step 12: Cross-post to Instagram (non-fatal) ──────────────────────
    # With instagram.trial.enabled the Reel goes out as a Trial Reel test
    # (youtube/trial_reels.py): the Short plus up to two flash-forward openings,
    # each to non-followers, and the one watched longest is reported to Discord.
    try:
        import trial_reels
        if trial_reels.settings(upload_channel)["enabled"]:
            print("[pipeline] Instagram: starting a Trial Reels test…")
            import upload_instagram
            from media_quality import read_words_sidecar
            ig_caption = upload_instagram.build_caption(
                chosen_title, script_data.get("description", chosen_title),
                upload_instagram._channel_settings(upload_channel).get("hashtags") or [])
            trial = trial_reels.launch(
                upload_channel, video_path, read_words_sidecar(voice_path), ig_caption, chosen_title,
                ctx={"word_count": script_data.get("word_count") or len(str(script_data.get("script", "")).split()),
                     "clip_count": len(set(footage_paths)),
                     "footage_source": log_entry.get("footage_source"),
                     "topic_fallback": bool(log_entry.get("topic_fallback"))},
                youtube_id=video_id,
            )
            ig_ok = trial["instagram_ok"]
            log_entry["instagram_trial"] = {k: v for k, v in trial.items() if k != "instagram_ok"}
        else:
            print("[pipeline] Uploading to Instagram…")
            ig_ok = upload_to_instagram(
                video_path=video_path,
                caption=script_data.get("description", chosen_title),
                channel=upload_channel,
                title=chosen_title,
            )
        log_entry["instagram_ok"] = ig_ok
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Instagram upload failed (non-fatal): {exc}")
        log_entry["instagram_ok"] = False

    # ── Step 13: Log ──────────────────────────────────────────────────────
    log_entry["status"] = "success"
    with PIPELINE_LOG.open("a") as fh:
        fh.write(json.dumps(log_entry) + "\n")

    # ── Step 13b: Sync to Vercel KV (non-fatal) ───────────────────────────
    try:
        from kv_sync import push_pipeline_run
        push_pipeline_run(log_entry)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] KV sync failed (non-fatal): {exc}")

    # ── Step 14: Register pending A/B test ────────────────────────────────
    # The ab_test_check.yml workflow evaluates this 24h later — no sleep thread needed.
    _register_pending_ab_test(
        video_id=video_id,
        title_a=script_data["title_a"],
        title_b=script_data["title_b"],
        channel=channel,
        title_used=title_choice,
        upload_channel=upload_channel,
        public_at=public_at,
    )

    # ── Step 15: Discord success notification ─────────────────────────────
    _send_discord(
        f"**[{channel.upper()}]** Video uploaded ✅"
        f"{'' if upload_channel == channel else f' → posted to {upload_channel.upper()} (rotation)'}\n"
        f"Title: {chosen_title[:80]}\n"
        f"Topic: {topic}\n"
        f"YouTube: https://youtu.be/{video_id}\n"
        f"TikTok: {'✅' if log_entry.get('tiktok_ok') else '⏭️ skipped'} | "
        f"Instagram: {'✅' if log_entry.get('instagram_ok') else '⏭️ skipped'}"
    )

    # ── Step 16: Clean up temp files ──────────────────────────────────────
    _cleanup_temp([voice_path, video_path] + footage_paths)
    print("[pipeline] Temp files cleaned up.\n")
    print(f"[pipeline] ✅ Pipeline complete for channel={channel}")


# ---------------------------------------------------------------------------
# Publishing cadence (channels/<channel>.yaml → publishing:)
# ---------------------------------------------------------------------------

_WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def publish_gate(channel: str, now: datetime | None = None) -> tuple[bool, str]:
    """
    Decide whether this channel publishes today, from its YAML:

        publishing:
          paused: false            # true = never publish (no API spend)
          days: [mon, wed, fri]    # omit = every day

    FORCE_PUBLISH=1 in the environment overrides both (manual runs).
    Anything unreadable fails open (publishes), so a config typo can never
    silently stop a channel.
    """
    if os.environ.get("FORCE_PUBLISH", "").strip() == "1":
        return True, "FORCE_PUBLISH=1"
    try:
        publishing = (_load_channel_config(channel) or {}).get("publishing") or {}
    except Exception as exc:  # noqa: BLE001
        return True, f"cadence config unreadable ({exc}); publishing"
    if publishing.get("paused"):
        return False, "channel is paused (publishing.paused: true in its YAML)"
    days = publishing.get("days")
    if days:
        today = _WEEKDAYS[(now or datetime.now(timezone.utc)).weekday()]
        wanted = [str(d).strip().lower()[:3] for d in days]
        if today not in wanted:
            return False, f"not a publishing day (today={today}, days={wanted})"
    return True, "scheduled"


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NDCH YouTube Pipeline")
    parser.add_argument(
        "--channel",
        required=True,
        choices=["finance", "tech", "luxury"],
        help="Which channel to run the pipeline for.",
    )
    args = parser.parse_args()
    allowed, why = publish_gate(args.channel)
    if not allowed:
        print(f"[pipeline] Skipping {args.channel}: {why}")
    else:
        try:
            run_pipeline(args.channel)
        except Exception as exc:  # noqa: BLE001
            _log_failure(exc)
            raise
