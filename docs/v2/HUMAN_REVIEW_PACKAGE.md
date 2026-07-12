# Human Review Package

Phase 14 of the integration/parity pass. Implementation: [`youtube/v2/review_package.py`](../../youtube/v2/review_package.py).

## Purpose
Every video Live Generation (Phase 9) produces needs to be reviewable by a human without that person having to dig through raw pipeline internals. `build_review_package(result, output_dir)` bundles everything into one directory per video, `{output_dir}/{video_id}/`:

- `rendered_video.mp4` — the actual rendered output, if rendering succeeded (`video_file_included: false` in the manifest otherwise — never a placeholder file pretending to be the video).
- `manifest.json` — everything else, structured (see below).
- `title_and_description.txt` — the plain-text title for a fast skim without opening the JSON.

## Manifest contents
```json
{
  "video_id": "...", "channel": "...", "title": "...", "topic_id": "...",
  "format_id": "...", "duration_seconds": 0.0, "word_count": 0, "scene_count": 0,
  "upload_status": "pending_review",
  "monetization_mode": "growth_priority", "affiliate_status": "disabled", "referral_link_status": "absent",
  "video_file_included": true, "render_time_seconds": 0.0, "blocked_reason": null,
  "tech_screen_recording_used": false,
  "cost": {"script_usd": 0.0, "voice_usd": 0.0, "footage_usd": 0.0, "render_usd": 0.0, "total_usd": 0.0},
  "providers_used": [{"provider": "openai", "model": "gpt-4o", "succeeded": true, "cost_usd": 0.0, "latency_seconds": 0.0, "retry_count": 0, "error": null}],
  "quality_gate": {"passed": true, "requires_human_review": false, "failed_checks": [], "warned_checks": [], "passed_checks": ["..."]},
  "scene_plan": [{"purpose": "hook", "media_type": "licensed_stock", "narration_start": 0.0, "narration_end": 4.0, "search_query": "..."}]
}
```

This directly satisfies the mission's per-video review-package content list: rendered video, full metadata, all Quality Gate scores/checks, cost, and affiliate/referral status — in one place, one file format, per video.

## Secret handling: fail closed, not fail open
Every string field is passed through `redact_known_secrets()` before being written (`_redact_json_strings()` walks the whole manifest structure recursively — nested provider-log error messages, Quality Gate check messages, everything). Beyond redaction, `build_review_package()` does a final check on the fully-assembled manifest JSON with `contains_secret_shaped_value()` and **raises `ReviewPackageError` instead of writing anything** if a secret-shaped value is still present — the "stop immediately if an artifact contains a secret-shaped value" mission condition, enforced in code rather than left as an instruction to remember. `tests/v2/test_review_package.py::test_secret_in_render_error_is_redacted_in_manifest` proves this against a simulated leaked-credential render failure.

## What is deliberately NOT in the package
- The `tech_screen_recording_used` field is a **boolean**, never the filesystem path — the path itself is local-machine/runner-specific information with no review value and no reason to expose.
- No referral URLs of any kind, ever (`affiliate_status`/`referral_link_status` are always `"disabled"`/`"absent"` while `AFFILIATE_CTA_ENABLED=false`, matching [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md)).
- No claim that the video was uploaded or published — `upload_status` only ever reflects `draft`/`pending_review`/`approved`, consistent with Live Generation never touching the YouTube API.

## Delivery
`.github/workflows/v2_live_generation.yml` uploads the whole `live_output/` directory (which contains `review_packages/` plus `summary.json`, an index across all videos in that batch) as a private GitHub Actions artifact, 30-day retention, scoped per-run (`live-review-{channel}-{run_id}`) so batches never collide or overwrite each other.
