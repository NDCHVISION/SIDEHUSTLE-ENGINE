# Live Generation

Phase 9 of the integration/parity pass. Real, fully rendered videos — real OpenAI script, real ElevenLabs/gTTS voice, real Pexels/Pixabay footage, real moviepy render — with **no YouTube upload**. Implementation: [`youtube/v2/live_generation.py`](../../youtube/v2/live_generation.py) (orchestrator), [`youtube/v2/live_run.py`](../../youtube/v2/live_run.py) (CLI), [`youtube/v2/review_package.py`](../../youtube/v2/review_package.py) (Phase 14 output bundling), [`.github/workflows/v2_live_generation.yml`](../../.github/workflows/v2_live_generation.yml) (execution).

## Why this is separate from `dry_run.py`
`dry_run.py` proves the pipeline's *logic* composes correctly using stub content — free, fast, no credentials. It cannot prove the pipeline produces a *watchable video*: a real script might be too short, ElevenLabs might reject a voice ID, Pexels might return nothing for a query, moviepy might fail on a malformed clip. Live Generation exists to catch exactly those failure modes before any of this is trusted with real cadence.

## What it wraps, not replaces
Every real provider call goes through the already-funded, already-live implementations, via [`youtube/v2/providers.py`](../../youtube/v2/providers.py)'s adapters:
- Script: `OpenAIScriptProvider` wraps `youtube/generate_script.py`.
- Voice: `ElevenLabsOrGTTSVoiceProvider` wraps `youtube/generate_voice.py`.
- Footage: `youtube/fetch_footage.py`'s `fetch_footage()` directly (real Pexels/Pixabay).
- Render: `youtube/generate_video.py`'s `generate_video()` directly (real moviepy/ffmpeg).

`generate_live_video()` (`live_generation.py`) is injectable on all four (`script_provider`, `voice_provider`, `fetch_footage_fn`, `render_fn`) — this is what let the whole orchestrator be tested with fakes (`tests/v2/test_live_generation.py`, 23 tests) with zero network calls, zero API cost, and no moviepy/ffmpeg dependency for the test suite itself. The real defaults only get imported and used when a param is left unset — i.e., in an actual `--live` run.

## What's real vs. what's still a stand-in
**Real**: script text, title, description, tags, voice audio, footage downloads (for scenes that use `licensed_stock`), the rendered MP4, cost, render time, Quality Gate evaluation against all of the above.

**Not built in this pass**: a live Topic Engine that discovers and ranks new topic candidates from scratch. `live_run.py` draws its topic seeds from `dry_run.py`'s `STUB_TOPICS` — these are genuinely well-formed, specific topics (not placeholder junk), just not the output of a real-time discovery/ranking system. Building that is a larger, separate effort; using curated topic seeds here isolates what Phase 9 actually needs to prove (does the render pipeline work end to end with real providers) from a different, larger question (does the topic-discovery algorithm pick good topics).

## Known limitation, found and fixed by the first real batch
The first actual `v2_live_generation.yml` run (2 Finance videos, real providers, $0.0039 total cost) exposed a real bug: `build_live_scene_plan()` picked Finance's first `CHANNEL_ALLOWED_MEDIA` entry (`"motion_graphic"`) for every scene, but no code anywhere in this repository — `dry_run.py`'s stub mode included — actually *renders* a motion graphic. Because `media_type` was never `"licensed_stock"`, no `search_query` was ever built, `fetch_footage()` was never called, `footage_paths` stayed empty, and `generate_video.py` correctly fell back to a solid-black `ColorClip` (confirmed post-hoc via `ffprobe`: the exported video's bitrate was ~41kbps, the signature of a frame with zero visual change). Audio was present and non-silent (`ffmpeg volumedetect`: mean -22dB, peak -6dB) — only the visual side was affected.

**Fix**: `LIVE_MODE_CAPABLE_MEDIA = {"licensed_stock", "screen_recording"}` — the only two media types with an actual working real-asset source in `--live` mode. `build_live_scene_plan()` now filters each channel's own `CHANNEL_ALLOWED_MEDIA` priority list down to this set before picking, so Finance/Luxury scenes resolve to `licensed_stock` (real Pexels/Pixabay footage) and Tech's non-proof scenes do too (only the proof scene uses `screen_recording`, and only when a real human-provided recording exists). Regression tests: `test_finance_scenes_resolve_to_licensed_stock_not_a_stub_only_type`, `test_luxury_scenes_resolve_to_licensed_stock`, `test_no_scene_ever_resolves_to_a_stub_only_media_type`, `test_finance_video_actually_calls_fetch_footage` (`tests/v2/test_live_generation.py`).

Downstream implication once a real motion-graphic/chart renderer is eventually built for Finance: add it to `LIVE_MODE_CAPABLE_MEDIA` and it starts getting picked automatically, per each channel's own already-declared priority order — no other code change needed.

## Never uploads
`generate_live_video()` and `live_run.py` have no code path that calls any YouTube API. `video.upload_status` only ever reaches `"approved"` or `"pending_review"` — never `"uploaded"` (confirmed by test: `test_monetization_mode_always_growth_priority_in_live_mode`). Actual upload is Phase 11's separate, `CANARY_MODE`-gated system ([`LIVE_VALIDATION_AND_CANARY.md`](LIVE_VALIDATION_AND_CANARY.md)), which this module has zero dependency on.

## Cost tracking
`CostBreakdown` (script_usd, voice_usd, footage_usd=0.0 always, render_usd=0.0 always — local compute isn't billed per-video) with a `.total_usd` property. Real numbers come from `GenerationLog.cost_usd` on each provider call (`providers.py`'s existing `estimate_openai_cost()`/`estimate_elevenlabs_cost()`), not an assumed flat rate.

## Secret handling
`redact_known_secrets()` and `contains_secret_shaped_value()` (`live_generation.py`) work against a fixed list of the actual secret env var names this workflow sets (`SECRET_ENV_VAR_NAMES`) — not a blanket "redact anything that looks long," which would also mangle legitimate content-fingerprint hashes and video IDs and hide real bugs. Every error message that could plausibly echo a raw API response (a render failure, a provider exception) is passed through `redact_known_secrets()` before being stored on `LiveGenerationResult.blocked_reason` or written into a review package. `review_package.py`'s `build_review_package()` additionally refuses to write anything at all — raises `ReviewPackageError` instead — if the fully-assembled manifest still contains a secret-shaped value after redaction. This is the "stop immediately if an artifact contains a secret-shaped value" mission condition, implemented as an enforced check, not a policy note.

## Execution: batched, human-gated GitHub Actions
Per the explicit plan agreed for this mission: `.github/workflows/v2_live_generation.yml` is `workflow_dispatch`-only (`channel`, `count` inputs), runs on NDCH's own already-configured secrets (this session never sees a secret value, only secret *names*, via `gh secret list`), and does **not** loop through batches automatically — each `gh workflow run` / Actions UI dispatch is one batch, with a human inspecting the resulting artifact before the next batch runs. Agreed batching: **2 Finance → inspect → 2 Tech → inspect → 2 Luxury → inspect → remaining videos to reach 5/channel, only if every prior batch was clean.**

### Stop conditions (apply to every batch)
Stop and do not proceed to the next batch if: a provider credential fails, a title is truncated, captions are missing/empty, a video fails to render, a Tech video lacks a real screen recording (**this is expected, correct behavior** per [`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md) when no human-curated recording exists yet — not itself a stop condition unless it's *unexpected* given what should be configured), a referral link appears anywhere in the output, the Quality Gate is bypassed, or an artifact contains a secret-shaped value (in which case `review_package.py` already refused to write it — check the workflow logs for the `ReviewPackageError`).

## Status as of this pass
Code, CLI, workflow, and tests are complete and green (`pytest tests/v2/` — see [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md) for the current total). **No batch has been triggered yet** — `gh workflow run` against `v2_live_generation.yml` requires a final explicit go-ahead given it spends real provider API cost, which is being sought as a separate checkpoint rather than assumed from this pass's build-out work.
