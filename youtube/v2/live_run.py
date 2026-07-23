"""
youtube/v2/live_run.py
Phase 9 CLI entry point: generates real, fully rendered videos via
youtube/v2/live_generation.py and writes a human review package (Phase 14,
youtube/v2/review_package.py) per video. NEVER uploads to YouTube — that
is Phase 11's separate, explicitly CANARY_MODE-gated path
(youtube/v2/canary.py). Intended to be run from
.github/workflows/v2_live_generation.yml with real provider credentials
already configured as repository secrets — this script never reads or
echoes a secret value directly; every provider call goes through
youtube/v2/providers.py's existing adapters, which read credentials from
the environment the same way the already-funded, already-live
generate_script.py/generate_voice.py do today.

Usage:
    PYTHONPATH=youtube python youtube/v2/live_run.py --channel finance --count 2 --output-dir out/
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from v2.dry_run import STUB_TOPICS
from v2.live_generation import generate_live_video, redact_known_secrets
from v2.review_package import ReviewPackageError, build_review_package


def _channel_config_for(channel: str) -> dict:
    """
    Resolves the real per-channel ElevenLabs voice ID from the
    ELEVENLABS_VOICE_ID_{CHANNEL} secret (same naming convention
    daily_upload.yml already uses for production). This was previously
    never wired through at all — generate_live_video() defaulted
    channel_config to None, so voice_id was always None regardless of
    whether the secret was actually configured, meaning ElevenLabs was
    never even attempted. See docs/v2/LIVE_GENERATION.md's ElevenLabs
    transparency fix.
    """
    return {"voice_id": os.environ.get(f"ELEVENLABS_VOICE_ID_{channel.upper()}", "").strip() or None}


def run_live_for_channel(channel: str, count: int, output_dir: str, topic_id: str | None = None) -> list[dict]:
    """
    topic_id (optional): render only this specific topic_id, ignoring
    --count's first-N-in-list-order selection. Added for the NDCH Finance
    V2 Proof Architecture mission's Phase 6 pilot requirement ("generate
    exactly one validation render" of a SPECIFIC new topic) — without
    this, count=1 always selects STUB_TOPICS[channel][0], which would
    keep rendering compound_100mo_20yr instead of any newly added topic
    that isn't first in the list. Backward compatible: omitting topic_id
    (the default) preserves the exact original --count behavior.
    """
    if topic_id is not None:
        topics = [t for t in STUB_TOPICS[channel] if t["topic_id"] == topic_id]
        if not topics:
            raise ValueError(f"No topic with topic_id={topic_id!r} found for channel={channel!r}")
    else:
        topics = STUB_TOPICS[channel][:count]
    channel_config = _channel_config_for(channel)
    summaries = []
    for topic in topics:
        print(f"[live_run] Generating {channel}/{topic['topic_id']}...", flush=True)
        result = generate_live_video(
            channel=channel, topic=topic, output_dir=str(Path(output_dir) / "raw"),
            channel_config=channel_config,
            # Scene-aware compositor (youtube/v2/compositor.py) — the real
            # fix for the confirmed defect where a required scene's asset
            # (validated case: the Finance counter graphic) could be
            # silently trimmed out of the final video by the legacy
            # renderer's flat-list concatenation. This is the actual
            # --live CLI path; render_fn's legacy behavior stays available
            # (and is what every existing test still exercises) but is no
            # longer what real live-generation runs use.
            use_scene_aware_compositor=True,
        )

        try:
            manifest = build_review_package(result, str(Path(output_dir) / "review_packages"))
        except ReviewPackageError as exc:
            print(f"[live_run] STOP: {redact_known_secrets(str(exc))}", file=sys.stderr, flush=True)
            raise

        summaries.append(manifest)

        status_icon = "OK" if manifest["video_file_included"] and manifest["quality_gate"]["passed"] else "REVIEW"
        print(
            f"[{status_icon}] {channel}/{topic['topic_id']}: "
            f"quality_gate_passed={manifest['quality_gate']['passed']} "
            f"requires_review={manifest['quality_gate']['requires_human_review']} "
            f"cost=${manifest['cost']['total_usd']:.4f} "
            f"upload_status={manifest['upload_status']}",
            flush=True,
        )
        if manifest["blocked_reason"]:
            print(f"    blocked_reason: {manifest['blocked_reason']}", flush=True)
        if manifest["quality_gate"]["failed_checks"]:
            for check in manifest["quality_gate"]["failed_checks"]:
                print(f"    FAILED [{check['name']}]: {check['message']}", flush=True)

    return summaries


def main() -> None:
    parser = argparse.ArgumentParser(description="NDCH V2 Live Generation — real videos, never uploaded")
    parser.add_argument("--channel", choices=["finance", "tech", "luxury"], required=True)
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--output-dir", default="live_generation_output")
    parser.add_argument("--topic-id", default=None, help="Render only this specific topic_id (overrides --count's selection)")
    args = parser.parse_args()

    topic_id = (args.topic_id or "").strip() or None
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)
    summaries = run_live_for_channel(args.channel, args.count, args.output_dir, topic_id=topic_id)

    index_path = Path(args.output_dir) / "summary.json"
    index_path.write_text(json.dumps(summaries, indent=2))

    total_cost = sum(s["cost"]["total_usd"] for s in summaries)
    passed_count = sum(1 for s in summaries if s["quality_gate"]["passed"])
    print(
        f"\n{'='*70}\n"
        f"NDCH V2 LIVE GENERATION — {channel_summary_line(args.channel, len(summaries), passed_count, total_cost)}\n"
        f"Never uploaded to YouTube. Summary: {index_path}\n"
        f"{'='*70}\n",
        flush=True,
    )

    blocking = [s for s in summaries if s["blocked_reason"] or not s["quality_gate"]["passed"]]
    if blocking:
        for s in blocking:
            reason = s["blocked_reason"] or "one or more reject-severity Quality Gate checks failed"
            print(f"[live_run] STOP-worthy result for {s['video_id']}: {reason}", file=sys.stderr, flush=True)
        print(
            f"\n[live_run] {len(blocking)}/{len(summaries)} video(s) in this batch require a human "
            "stop-and-inspect before proceeding to the next batch (render/provider failure, or a "
            "reject-severity Quality Gate check that failed — e.g. a Tech video with no real screen "
            "recording, see docs/v2/TECH_SCREEN_RECORDING.md). Exiting non-zero on purpose.",
            file=sys.stderr, flush=True,
        )
        sys.exit(1)


def channel_summary_line(channel: str, count: int, passed_count: int, total_cost: float) -> str:
    return f"{channel}: {count} video(s), {passed_count} passed cleanly, total cost ${total_cost:.4f}"


if __name__ == "__main__":
    main()
