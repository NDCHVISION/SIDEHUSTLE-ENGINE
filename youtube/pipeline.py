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
from generate_voice import generate_voice
from research import research_topic
from upload_instagram import upload_to_instagram
from upload_tiktok import upload_to_tiktok
from upload_youtube import upload_video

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
ANALYTICS_BIAS = 0.60   # 60%: use proven analytics winners
TRENDING_BIAS = 0.25    # 25%: use live trending topics
# remaining 15%: random seed topic

REQUEST_TIMEOUT = 10


# ---------------------------------------------------------------------------
# Discord notifications
# ---------------------------------------------------------------------------

def _send_discord(message: str, is_error: bool = False) -> None:
    """Post a message to Discord via webhook. Non-fatal."""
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


def _select_topic(channel: str, niche: str, seed_topics: list[str]) -> str:
    """
    Select a topic using a three-tier priority:
      60%  — proven analytics winners (top performers from last 30 days + A/B logs)
      25%  — live trending topics from Google Trends
      15%  — random seed topic (guaranteed fallback)
    """
    roll = random.random()

    # ── Tier 1: Analytics winners ─────────────────────────────────────────
    if roll < ANALYTICS_BIAS:
        try:
            analytics_path = Path(__file__).parent.parent / f"analytics_{channel}.json"
            if analytics_path.exists():
                with analytics_path.open() as f:
                    summary = json.load(f)
                winning_topics = summary.get("top_topics", [])
                if winning_topics:
                    return random.choice(winning_topics)
        except Exception:  # noqa: BLE001
            pass

    # ── Tier 2: Trending topics ───────────────────────────────────────────
    if roll < ANALYTICS_BIAS + TRENDING_BIAS:
        try:
            from trending_topics import get_trending_topics
            trending = get_trending_topics(niche, count=5)
            if trending:
                return random.choice(trending)
        except Exception:  # noqa: BLE001
            pass

    # ── Tier 3: Seed topics (always available) ────────────────────────────
    return random.choice(seed_topics)


def _cleanup_temp(paths: list[str]) -> None:
    """Delete temporary files after successful upload."""
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass


def _register_pending_ab_test(
    video_id: str,
    title_a: str,
    title_b: str,
    channel: str,
    title_used: str,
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

    Returns True if the queue entry was consumed (uploaded or marked
    failed) — the caller should return immediately either way, since a
    dead queue entry is marked STATUS_FAILED, not retried in the same
    run. Returns False only if the queue itself couldn't be read (falls
    through to normal generation).
    """
    from upload_queue import download_queued_asset, mark_failed, mark_uploaded

    print(f"[pipeline] Queue: found pending entry for {channel} — topic_id={entry.get('topic_id')}")
    video_path = None
    try:
        video_path = download_queued_asset(entry, TEMP_DIR / "queue_download")
        print(f"[pipeline] Queue: downloaded {video_path}")

        title_choice = random.choice(["a", "b"])
        chosen_title = entry["title_a"] if title_choice == "a" else entry["title_b"]

        video_id = upload_video(
            video_path=video_path,
            title=chosen_title,
            description=entry.get("description", ""),
            tags=entry.get("tags", []),
            channel=channel,
        )
        print(f"[pipeline] Queue: YouTube video_id={video_id}")

        log_entry: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "channel": channel,
            "status": "success",
            "source": "v2_queue",
            "topic": entry.get("topic_id"),
            "title_a": entry["title_a"],
            "title_b": entry["title_b"],
            "youtube_video_id": video_id,
            "title_used": title_choice,
        }

        try:
            tiktok_ok = upload_to_tiktok(video_path=video_path, description=entry.get("description", chosen_title), channel=channel)
            log_entry["tiktok_ok"] = tiktok_ok
        except Exception as exc:  # noqa: BLE001
            print(f"[pipeline] Queue: TikTok upload failed (non-fatal): {exc}")
            log_entry["tiktok_ok"] = False

        try:
            ig_ok = upload_to_instagram(video_path=video_path, caption=entry.get("description", chosen_title), channel=channel)
            log_entry["instagram_ok"] = ig_ok
        except Exception as exc:  # noqa: BLE001
            print(f"[pipeline] Queue: Instagram upload failed (non-fatal): {exc}")
            log_entry["instagram_ok"] = False

        with PIPELINE_LOG.open("a") as fh:
            fh.write(json.dumps(log_entry) + "\n")

        try:
            from kv_sync import push_pipeline_run
            push_pipeline_run(log_entry)
        except Exception as exc:  # noqa: BLE001
            print(f"[pipeline] Queue: KV sync failed (non-fatal): {exc}")

        _register_pending_ab_test(
            video_id=video_id, title_a=entry["title_a"], title_b=entry["title_b"],
            channel=channel, title_used=title_choice,
        )

        mark_uploaded(entry, video_id)

        _send_discord(
            f"**[{channel.upper()}]** Queued video uploaded ✅ (topic={entry.get('topic_id')})\n"
            f"Title: {chosen_title[:80]}\n"
            f"YouTube: https://youtu.be/{video_id}\n"
            f"TikTok: {'✅' if log_entry.get('tiktok_ok') else '⏭️ skipped'} | "
            f"Instagram: {'✅' if log_entry.get('instagram_ok') else '⏭️ skipped'}"
        )
        return True

    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue: upload failed for topic_id={entry.get('topic_id')}: {exc}")
        mark_failed(entry, str(exc))
        _send_discord(f"[{channel}] Queued upload FAILED for topic_id={entry.get('topic_id')}: {exc}", is_error=True)
        return True
    finally:
        if video_path:
            _cleanup_temp([video_path])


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
        from upload_queue import pop_next_queued_video
        queued_entry = pop_next_queued_video(channel)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Queue check failed (non-fatal, falling through to generation): {exc}")
        queued_entry = None

    if queued_entry is not None:
        _run_from_queue(channel, queued_entry)
        return

    temp_files: list[str] = []
    log_entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "channel": channel,
        "status": "started",
    }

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

    # ── Step 2: Load analytics ────────────────────────────────────────────
    try:
        analytics = get_analytics_summary(channel)
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Analytics unavailable: {exc} — using seed topics.")
        analytics = {"top_topics": [], "avg_ctr": 0.0, "avg_view_duration": 0.0, "top_video_titles": []}

    # ── Step 3: Select topic ──────────────────────────────────────────────
    seed_topics = cfg.get("topics_seed", ["general tips"])
    niche = cfg.get("niche", channel)
    topic = _select_topic(channel, niche, seed_topics)
    print(f"[pipeline] Topic: {topic}")
    log_entry["topic"] = topic

    # ── Step 3b: Research topic (non-fatal) ───────────────────────────────
    research_brief = ""
    try:
        print("[pipeline] Researching topic with Perplexity…")
        research_brief = research_topic(topic, niche)
        if research_brief:
            print(f"[pipeline] Research brief ready ({len(research_brief)} chars)")
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] Research step failed (non-fatal): {exc}")

    # ── Step 4: Select hook ───────────────────────────────────────────────
    try:
        hooks = _load_hooks(channel)
        hook = random.choice(hooks)
        print(f"[pipeline] Hook: {hook[:80]}…")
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
        print("[pipeline] Generating script…")
        script_data = generate_script(
            cfg, hook, topic, affiliates, research_brief=research_brief
        )
        print(f"[pipeline] Script generated ({script_data.get('word_count', 0)} words)")
        log_entry["title_a"] = script_data.get("title_a")
        log_entry["title_b"] = script_data.get("title_b")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 6 FAILED (generate script): {exc}", is_error=True)
        raise

    # ── Step 7: Generate voice ────────────────────────────────────────────
    try:
        print("[pipeline] Generating voice…")
        voice_path = str(TEMP_DIR / f"{channel}_voice_{datetime.now().strftime('%H%M%S')}.mp3")
        voice_path = generate_voice(
            script=script_data["script"],
            voice_id=cfg.get("voice_id", "") if os.environ.get("VOICE_MODE", "premium") == "premium" else "",
            output_path=voice_path,
            channel=channel,
        )
        temp_files.append(voice_path)
        print(f"[pipeline] Voice: {voice_path}")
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
            footage_paths = fetch_footage(keywords, count=8, topic=topic)
            temp_files.extend(footage_paths)
            print(f"[pipeline] Stock footage clips: {len(footage_paths)}")
        except Exception as exc:
            _send_discord(f"[{channel}] Step 8b FAILED (fetch footage): {exc}", is_error=True)
            raise

    # ── Step 9: Generate video ────────────────────────────────────────────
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
        )
        temp_files.append(video_path)
        print(f"[pipeline] Video: {video_path}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 9 FAILED (generate video): {exc}", is_error=True)
        raise

    # ── Step 10: Upload to YouTube ────────────────────────────────────────
    try:
        print("[pipeline] Uploading to YouTube…")
        title_choice = random.choice(["a", "b"])
        chosen_title = script_data["title_a"] if title_choice == "a" else script_data["title_b"]

        video_id = upload_video(
            video_path=video_path,
            title=chosen_title,
            description=script_data.get("description", ""),
            tags=script_data.get("tags", cfg.get("seo_tags", [])),
            channel=channel,
        )
        print(f"[pipeline] YouTube video_id: {video_id}")
        log_entry["youtube_video_id"] = video_id
        log_entry["title_used"] = title_choice
    except Exception as exc:
        _send_discord(f"[{channel}] Step 10 FAILED (YouTube upload): {exc}", is_error=True)
        raise

    # ── Step 11: Cross-post to TikTok (non-fatal) ────────────────────────
    try:
        print("[pipeline] Uploading to TikTok…")
        tiktok_ok = upload_to_tiktok(
            video_path=video_path,
            description=script_data.get("description", chosen_title),
            channel=channel,
        )
        log_entry["tiktok_ok"] = tiktok_ok
    except Exception as exc:  # noqa: BLE001
        print(f"[pipeline] TikTok upload failed (non-fatal): {exc}")
        log_entry["tiktok_ok"] = False

    # ── Step 12: Cross-post to Instagram (non-fatal) ──────────────────────
    try:
        print("[pipeline] Uploading to Instagram…")
        ig_ok = upload_to_instagram(
            video_path=video_path,
            caption=script_data.get("description", chosen_title),
            channel=channel,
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
    )

    # ── Step 15: Discord success notification ─────────────────────────────
    _send_discord(
        f"**[{channel.upper()}]** Video uploaded ✅\n"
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
    run_pipeline(args.channel)
