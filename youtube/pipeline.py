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
import threading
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
from generate_script import generate_script
from generate_video import generate_video
from generate_voice import generate_voice
from upload_instagram import upload_to_instagram
from upload_tiktok import upload_to_tiktok
from upload_youtube import upload_video

PIPELINE_LOG = Path(__file__).parent.parent / "pipeline_log.jsonl"
TEMP_DIR = Path(__file__).parent.parent / "temp"
CHANNELS_DIR = Path(__file__).parent / "channels"
HOOKS_DIR = Path(__file__).parent / "hooks"
AFFILIATES_DIR = Path(__file__).parent / "affiliates"

PROVEN_TOPIC_BIAS = 0.7  # 70% chance to pick an analytics winner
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


def _select_topic(channel: str, seed_topics: list[str]) -> str:
    """
    Select a topic using analytics (70% of the time) or random seed (30%).
    Falls back to seed topics if analytics returns nothing.
    """
    if random.random() < PROVEN_TOPIC_BIAS:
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
    return random.choice(seed_topics)


def _cleanup_temp(paths: list[str]) -> None:
    """Delete temporary files after successful upload."""
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_pipeline(channel: str) -> None:
    """
    Full automation pipeline for one channel.

    Steps:
        1.  Load channel config
        2.  Load analytics summary (bias topics)
        3.  Select topic
        4.  Select random hook
        5.  Load affiliates
        6.  Generate script
        7.  Generate voice
        8.  Fetch footage
        9.  Generate video
        10. Upload to YouTube → get video_id
        11. Cross-post to TikTok (non-fatal)
        12. Cross-post to Instagram (non-fatal)
        13. Log to pipeline_log.jsonl
        14. Send Discord success notification
        15. Schedule A/B test (async thread, 24h wait)
        16. Clean up temp files
    """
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
    topic = _select_topic(channel, seed_topics)
    print(f"[pipeline] Topic: {topic}")
    log_entry["topic"] = topic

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
        script_data = generate_script(cfg, hook, topic, affiliates)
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
        )
        temp_files.append(voice_path)
        print(f"[pipeline] Voice: {voice_path}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 7 FAILED (generate voice): {exc}", is_error=True)
        raise

    # ── Step 8: Fetch footage ─────────────────────────────────────────────
    try:
        print("[pipeline] Fetching footage…")
        keywords = extract_keywords(script_data["script"], topic=topic, niche=channel)
        if not keywords:
            keywords = topic.split()[:3]
        footage_paths = fetch_footage(keywords, count=8)
        temp_files.extend(footage_paths)
        print(f"[pipeline] Footage clips: {len(footage_paths)}")
    except Exception as exc:
        _send_discord(f"[{channel}] Step 8 FAILED (fetch footage): {exc}", is_error=True)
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
        # Randomly choose title_a or title_b for A/B test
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

    # ── Step 14: Discord success notification ─────────────────────────────
    _send_discord(
        f"**[{channel.upper()}]** Video uploaded ✅\n"
        f"Title: {chosen_title[:80]}\n"
        f"Topic: {topic}\n"
        f"YouTube: https://youtu.be/{video_id}\n"
        f"TikTok: {'✅' if log_entry.get('tiktok_ok') else '⏭️ skipped'} | "
        f"Instagram: {'✅' if log_entry.get('instagram_ok') else '⏭️ skipped'}"
    )

    # ── Step 15: Schedule A/B test (async, 24h wait) ──────────────────────
    def _run_ab():
        from ab_test import run_ab_test
        run_ab_test(
            video_id=video_id,
            title_a=script_data["title_a"],
            title_b=script_data["title_b"],
            channel=channel,
            title_used=title_choice,
        )

    ab_thread = threading.Thread(target=_run_ab, daemon=True)
    ab_thread.start()
    print("[pipeline] A/B test scheduled (24h).")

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
