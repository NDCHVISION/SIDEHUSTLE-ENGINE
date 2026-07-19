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
                "scene_id": s.scene_id, "purpose": s.purpose, "purpose_family": s.purpose_family,
                "media_type": s.media_type,
                "narration_start": s.narration_start, "narration_end": s.narration_end,
                "search_query": s.search_query,
                "visual_source_strategy": s.visual_source_strategy,
                "background_asset_id": s.background_asset_id,
            }
            for s in result.scenes
        ],
        # Visual sourcing report (docs/v2/VISUAL_SOURCING_POLICY.md): every
        # footage candidate the Director's search actually considered —
        # selected AND rejected — with real provenance. Never fabricated
        # after the fact; these are the literal FootageCandidate records
        # produced during generation. Not secret data (public stock-site
        # URLs), so redact_known_secrets() is a no-op here but still runs
        # via _redact_json_strings() below for defense in depth.
        "visual_sourcing_report": {
            "fallback_events": result.fallback_events,
            "footage_candidates": [
                {
                    "provider": c.provider, "selected": c.selected,
                    "download_url": c.download_url, "page_url": c.page_url,
                    "license": c.license, "query": c.query, "tags": c.tags,
                    "rejection_reason": c.rejection_reason,
                    "needs_human_review": c.needs_human_review, "review_reason": c.review_reason,
                }
                for c in result.footage_search_report
            ],
            # Hybrid-scene background asset-cache provenance (user-mandated
            # constraint C, docs/v2/LIVE_GENERATION.md hybrid-attention-
            # architecture pilot) — keyed by scene_id, real values pulled
            # from the actual AssetRecord reused/created during generation
            # (schema.py's AssetRecord + storage.py's LocalFileStorageAdapter),
            # never fabricated. Empty for every non-hybrid scene/run.
            "background_asset_provenance": result.background_asset_provenance,
        },
        # Scene-fulfillment report (youtube/v2/compositor.py's
        # analyze_scene_fulfillment) — only populated when
        # use_scene_aware_compositor=True was used for this generation.
        # Empty list (not an error) for the legacy render_fn path, which
        # has no per-scene analysis to report.
        "scene_fulfillment_report": {
            "results": [r.as_dict() for r in result.scene_fulfillment_results],
            "all_required_scenes_passed": (
                all(r.passed for r in result.scene_fulfillment_results)
                if result.scene_fulfillment_results else None
            ),
        },
        "caption_layout_report": (
            (result.compositor_report or {}).get("caption_layout_report")
        ),
        # Canonical Evidence Contract mission — the actual generated
        # script/title/description text (previously discarded after use;
        # only video.title and word_count ever reached the review
        # package), plus the real alignment reports so a human reviewer
        # can see exactly what was checked and why it passed or failed.
        "script": redact_known_secrets(result.script_result.script) if result.script_result else None,
        "title_a": redact_known_secrets(result.script_result.title_a) if result.script_result else None,
        "title_b": redact_known_secrets(result.script_result.title_b) if result.script_result else None,
        "description": redact_known_secrets(result.script_result.description) if result.script_result else None,
        "tags": list(result.script_result.tags) if result.script_result else [],
        "canonical_evidence_contract": result.canonical_evidence_contract,
        "script_evidence_alignment": result.script_evidence_alignment,
        "script_evidence_alignment_attempts": result.script_evidence_alignment_attempts,
        "cross_modal_alignment": result.cross_modal_alignment,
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
        f"TITLE (A): {manifest['title_a'] or manifest['title']}\n"
        f"TITLE (B): {manifest['title_b'] or ''}\n\n"
        f"DESCRIPTION:\n{manifest['description'] or ''}\n\n"
        f"TAGS: {', '.join(manifest['tags'])}\n\n"
        f"WORD COUNT: {video.word_count}\n"
    )
    if manifest["script"] is not None:
        (package_dir / "script.txt").write_text(manifest["script"])
    if manifest["canonical_evidence_contract"] is not None:
        (package_dir / "canonical_evidence_contract.json").write_text(
            json.dumps(manifest["canonical_evidence_contract"], indent=2)
        )
    if manifest["script_evidence_alignment"] is not None:
        (package_dir / "script_evidence_alignment_report.json").write_text(
            json.dumps(manifest["script_evidence_alignment"], indent=2)
        )
    if manifest["cross_modal_alignment"] is not None:
        (package_dir / "cross_modal_alignment_report.json").write_text(
            json.dumps(manifest["cross_modal_alignment"], indent=2)
        )
    (package_dir / "visual_sourcing_report.json").write_text(
        json.dumps(manifest["visual_sourcing_report"], indent=2)
    )
    (package_dir / "visual_sourcing_report.md").write_text(
        _build_visual_sourcing_report_markdown(manifest)
    )
    (package_dir / "scene_fulfillment_report.json").write_text(
        json.dumps(manifest["scene_fulfillment_report"], indent=2)
    )
    if manifest["caption_layout_report"] is not None:
        (package_dir / "caption_layout_report.json").write_text(
            json.dumps(manifest["caption_layout_report"], indent=2)
        )

    return manifest


def _build_visual_sourcing_report_markdown(manifest: dict[str, Any]) -> str:
    """
    Human-readable companion to the manifest's visual_sourcing_report
    JSON (docs/v2/VISUAL_SOURCING_POLICY.md) — per-scene source strategy,
    every footage candidate considered with real provenance (provider,
    URL, license, query), and why each was selected or rejected. Built
    entirely from data already captured during generation — nothing here
    is inferred or fabricated after the fact.
    """
    lines = [f"# Visual Sourcing Report — {manifest['video_id']}", ""]

    lines.append("## Per-scene strategy")
    for scene in manifest["scene_plan"]:
        strategy = scene.get("visual_source_strategy")
        lines.append(f"### {scene['purpose']} ({scene['narration_start']}s–{scene['narration_end']}s)")
        lines.append(f"- **Actual media type used**: `{scene['media_type']}`")
        if strategy:
            lines.append(f"- Primary source: `{strategy['primary_source']}`")
            lines.append(f"- Secondary source: `{strategy['secondary_source']}`")
            lines.append(f"- Fallback source: `{strategy['fallback_source']}`")
            lines.append(f"- Search intent: {strategy['search_intent']}")
            if strategy["search_queries"]:
                lines.append(f"- Search queries: {', '.join(strategy['search_queries'])}")
            if strategy["exclusions"]:
                lines.append(f"- Exclusions: {', '.join(strategy['exclusions'])}")
            if strategy["ranking_criteria"]:
                lines.append(f"- Ranking criteria: {', '.join(strategy['ranking_criteria'])}")
            lines.append(f"- Cache policy: {strategy['cache_policy']}")
        else:
            lines.append("- No Director strategy recorded for this scene (Tech screen-recording path).")
        lines.append("")

    fallback_events = manifest["visual_sourcing_report"]["fallback_events"]
    if fallback_events:
        lines.append("## Fallbacks used")
        for event in fallback_events:
            lines.append(
                f"- **{event['purpose']}** (scene `{event['scene_id']}`): "
                f"fell back to `{event['fallback_used']}` — {event['reason']}"
            )
        lines.append("")

    background_provenance = manifest["visual_sourcing_report"]["background_asset_provenance"]
    if background_provenance:
        lines.append("## Hybrid background assets")
        scenes_by_id = {s["scene_id"]: s for s in manifest["scene_plan"]}
        for scene_id, entry in background_provenance.items():
            scene = scenes_by_id.get(scene_id, {})
            lines.append(
                f"- **{scene.get('purpose', scene_id)}** (scene `{scene_id}`): "
                f"{'reused' if entry['reused'] else 'freshly sourced'} — "
                f"use_count={entry['use_count']}, last_used_at={entry['last_used_at']}, "
                f"asset=`{scene.get('background_asset_id')}`"
            )
        lines.append("")

    candidates = manifest["visual_sourcing_report"]["footage_candidates"]
    selected = [c for c in candidates if c["selected"]]
    rejected = [c for c in candidates if not c["selected"]]

    lines.append(f"## Selected assets ({len(selected)})")
    if selected:
        for c in selected:
            lines.append(f"- **{c['provider']}** — query: {c['query']!r}")
            lines.append(f"  - Page: {c['page_url']}")
            lines.append(f"  - License: {c['license']}")
            if c["tags"]:
                lines.append(f"  - Tags: {', '.join(c['tags'])}")
    else:
        lines.append("- (none — every scene used a source other than free footage, or no candidates were selected)")
    lines.append("")

    lines.append(f"## Rejected assets ({len(rejected)})")
    if rejected:
        for c in rejected:
            lines.append(f"- **{c['provider']}** — query: {c['query']!r} — **reason**: {c['rejection_reason']}")
            lines.append(f"  - Page: {c['page_url']}")
    else:
        lines.append("- (none)")
    lines.append("")

    return "\n".join(lines)
