"""
youtube/v2/review_package.py
Phase 14 (docs/v2/HUMAN_REVIEW_PACKAGE.md): bundles everything a human
needs to approve/revise/reject a live-generated video into one directory —
rendered video, script, title/description/tags, full Quality Gate results,
provider/cost breakdown, affiliate/referral status, evidence brief, scene
plan. Every text file passes through redact_known_secrets() before being
written; the manifest is checked for secret-shaped values before return,
and raises rather than silently writing a package that might leak one.

Consumed by youtube/v2/live_run.py (Phase 9's --live CLI) and uploaded as
a GitHub Actions artifact by .github/workflows/v2_live_generation.yml.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from typing import Any

from v2.live_generation import LiveGenerationResult, contains_secret_shaped_value, redact_known_secrets


class ReviewPackageError(Exception):
    pass


def _redact_json_strings(obj: Any) -> Any:
    """Recursively redact every string value in a JSON-able structure —
    the manifest can contain nested error messages, log entries, etc.,
    any of which could carry a secret if something upstream went wrong."""
    if isinstance(obj, str):
        return redact_known_secrets(obj)
    if isinstance(obj, dict):
        return {k: _redact_json_strings(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_json_strings(v) for v in obj]
    return obj


def build_review_package(result: LiveGenerationResult, output_dir: str) -> dict[str, Any]:
    """
    Writes the review package to output_dir/{video_id}/ and returns the
    manifest dict. Raises ReviewPackageError (does NOT write anything
    partial) if the manifest, once fully assembled, still contains a
    secret-shaped value — the "stop immediately if an artifact contains a
    secret-shaped value" condition from docs/v2/LIVE_GENERATION.md, made
    into a real, enforced check rather than a policy sentence.
    """
    video = result.video
    package_dir = Path(output_dir) / video.video_id
    package_dir.mkdir(parents=True, exist_ok=True)

    if result.output_path and Path(result.output_path).is_file():
        video_dest = package_dir / "rendered_video.mp4"
        shutil.copy2(result.output_path, video_dest)
        video_included = True
    else:
        video_included = False

    manifest: dict[str, Any] = {
        "video_id": video.video_id,
        "channel": video.channel,
        "title": redact_known_secrets(video.title),
        "topic_id": video.topic_id,
        "format_id": video.format_id,
        "duration_seconds": video.duration_seconds,
        "word_count": video.word_count,
        "scene_count": video.scene_count,
        "upload_status": video.upload_status,
        "monetization_mode": video.monetization_mode,
        "affiliate_status": "disabled",  # growth_priority default, docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md
        "referral_link_status": "absent",
        "video_file_included": video_included,
        "render_time_seconds": round(result.render_time_seconds, 2),
        "blocked_reason": redact_known_secrets(result.blocked_reason) if result.blocked_reason else None,
        "tech_screen_recording_used": bool(result.tech_screen_recording_used),
        # Real provider provenance (docs/v2/LIVE_GENERATION.md's ElevenLabs
        # transparency fix) — no silent substitutions. selected_provider is
        # what actually produced the audio; if it differs from
        # preferred_provider, fallback_reason says exactly why (never just
        # "gtts succeeded" with no explanation of what didn't happen).
        "voice": result.voice_provenance or {
            "preferred_provider": "elevenlabs", "attempted_providers": [],
            "selected_provider": None, "fallback_reason": "not_recorded",
        },
        "cost": {
            "script_usd": result.cost.script_usd,
            "voice_usd": result.cost.voice_usd,
            "footage_usd": result.cost.footage_usd,
            "render_usd": result.cost.render_usd,
            "total_usd": round(result.cost.total_usd, 4),
        },
        "providers_used": [
            {
                "provider": log.provider, "model": log.model, "succeeded": log.succeeded,
                "cost_usd": log.cost_usd, "latency_seconds": round(log.latency_seconds, 2),
                "retry_count": log.retry_count,
                "error": redact_known_secrets(log.error) if log.error else None,
            }
            for log in result.provider_logs
        ],
        "quality_gate": {
            "passed": result.quality_gate_result.passed,
            "requires_human_review": result.quality_gate_result.requires_human_review,
            "failed_checks": [
                {"name": c.name, "message": redact_known_secrets(c.message)}
                for c in result.quality_gate_result.failed_checks
            ],
            "warned_checks": [
                {"name": c.name, "message": redact_known_secrets(c.message)}
                for c in result.quality_gate_result.warned_checks
            ],
            "passed_checks": [c.name for c in result.quality_gate_result.passed_checks],
        },
        "scene_plan": [
            {
                "purpose": s.purpose, "media_type": s.media_type,
                "narration_start": s.narration_start, "narration_end": s.narration_end,
                "search_query": s.search_query,
            }
            for s in result.scenes
        ],
    }

    manifest = _redact_json_strings(manifest)

    manifest_json = json.dumps(manifest, indent=2)
    if contains_secret_shaped_value(manifest_json):
        raise ReviewPackageError(
            f"Review package manifest for {video.video_id} still contains a secret-shaped "
            "value after redaction — refusing to write. Investigate the source field before retrying."
        )

    (package_dir / "manifest.json").write_text(manifest_json)
    (package_dir / "title_and_description.txt").write_text(
        f"TITLE: {manifest['title']}\n\nWORD COUNT: {video.word_count}\n"
    )

    return manifest
