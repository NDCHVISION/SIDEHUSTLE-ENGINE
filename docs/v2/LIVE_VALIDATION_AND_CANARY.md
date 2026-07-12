# Live Generation Validation & Canary Rollout

Originally written as a design-only document in the hardening pass (Phases 7-8), when `--live` mode and the canary upload path were both specified but not yet built. **Rewritten in this pass to match actual code** — `--live` (Phase 9) and `CANARY_MODE`/`canary.py` (Phase 11) now exist. See [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md).

## Live Generation Validation Workflow (Phase 9, built)

```
PYTHONPATH=youtube python youtube/v2/live_run.py --channel finance --count 2 --output-dir out/
```

Implemented in [`youtube/v2/live_generation.py`](../../youtube/v2/live_generation.py)/[`live_run.py`](../../youtube/v2/live_run.py) — real `OpenAIScriptProvider`/`ElevenLabsOrGTTSVoiceProvider` (`youtube/v2/providers.py`), real `fetch_footage.py` calls, real `generate_video.py` render. Still **never calls `upload_youtube.py`** — see [`LIVE_GENERATION.md`](LIVE_GENERATION.md) for the full design and [`.github/workflows/v2_live_generation.yml`](../../.github/workflows/v2_live_generation.yml) for execution. Output: a real rendered video plus a full [human review package](HUMAN_REVIEW_PACKAGE.md) per attempt, held as a private artifact, never published.

### Validation checklist (per generated video, human-reviewed)
| Check | What to verify |
|---|---|
| Script | Reads naturally aloud; matches the channel's cognitive signature ([CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)); no evidence-validation failures |
| Voice | Correct provider used (ElevenLabs vs. gTTS, per `VOICE_MODE`); audio is intelligible, correctly paced against the script |
| Timing | Total duration within the channel's target range; scene timings sum correctly to the narration |
| Captions | Present, readable, don't obscure key visual content (`captions_non_empty` check is necessary but not sufficient — a human still confirms placement/timing) |
| Render | No corrupted frames, no audio/video desync, correct aspect ratio (9:16) |
| Visual quality | Scenes match their `visual_subject`/`visual_action`; free-tier stock footage is actually relevant, not just topically adjacent |
| Proof alignment | Finance: the on-screen number matches the spoken claim; **Tech: the screen recording actually shows the claimed capability — enforced in code now, not just a review note (Quality Gate check #20, [`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md))**; Luxury: the visual matches the sourced claim |
| Cost | `manifest.json`'s `cost.total_usd` (real `GenerationLog.cost_usd` sums, not an estimate) matches [COST_MODEL.md](COST_MODEL.md)'s ballpark (~$0.005–$0.08) |
| Render time | `manifest.json`'s `render_time_seconds` — informs whether the pipeline fits comfortably inside a GitHub Actions job's time budget |
| No secrets | `review_package.py` already refuses to write a package containing a secret-shaped value (raises `ReviewPackageError`) — a human reviewing a successfully-written package doesn't need to separately hunt for this, but should still eyeball description/tags for anything that looks like it slipped past redaction |

**Exit criterion**: at least 5 videos per channel pass this checklist with no reject-severity Quality Gate failures, reviewed by a human, before any canary upload is attempted for that channel.

## Canary Upload (Phase 11, built)

`youtube/v2/canary.py`'s `run_canary_upload()` is the only code path that can call the real YouTube API. Gated, in order, by:
1. `CANARY_MODE` flag (`youtube/v2/flags.py`, defaults `False`).
2. Recorded human approval (`CanaryUploadRequest.human_approved=True` and a non-empty `human_approved_by`).
3. Idempotency reconciliation (`youtube/v2/idempotency.py`) — a retry or crash can never produce a duplicate upload; proven directly by `tests/v2/test_canary.py::TestIdempotency`.

Every upload is **unlisted** — `youtube/upload_youtube.py`'s `upload_video()` gained an additive `privacy_status` parameter (default `"public"`, unchanged for every existing caller) that `canary.py` always sets to `"unlisted"`. Affiliate/referral content is stripped via `strip_affiliate_metadata_for_growth_mode()` regardless of the video's own `monetization_mode`, and `analytics_status` is set to `DataState.UNAVAILABLE` after upload — honest "we haven't fetched anything yet," never an assumed number.

### Sequence: Finance → Tech → Luxury
Deliberately in this order, **not** starting with Luxury — Luxury is the channel that already works well ([YOUTUBE_PERFORMANCE_AUDIT.md](../audits/YOUTUBE_PERFORMANCE_AUDIT.md)); canarying V2 there first risks visibly regressing the one channel with the least room for the new system to prove itself against a low baseline. Finance and Tech have the most to gain and the least to lose from early V2 exposure. Tech's canary is additionally gated on `TECH_SCREEN_RECORDING_DIR` actually being populated (Phase 10) — a Tech video without a real screen recording should never reach the canary step at all, since it will have already failed Quality Gate check #20 upstream.

### Analytics checkpoints
At 1h, 6h, and 24h post-canary-upload, check: did the `DataState` truth model actually report `LIVE` data (proving the analytics integration works end-to-end against a real video, not just against `dry_run.py`'s stub)? Any `API_ERROR`/`UNAUTHORIZED` state here is a launch-blocking bug, not a metrics footnote. `compute_analytics_completeness()` ([`ANALYTICS_COMPLETENESS.md`](ANALYTICS_COMPLETENESS.md), built this pass) is the mechanized version of this check.

### Rollback triggers (any one is sufficient to halt and revert to `CANARY_MODE=false`)
- A Quality Gate check that passed in the live-generation review fails against 2+ consecutive canary uploads (signals the review missed something a real live video exposes).
- `run_canary_upload()` reports `decision="blocked"` due to an upload error on any attempt — `tests/v2/test_canary.py::TestUploadFailureHandling` confirms this never silently marks the video uploaded.
- Any secret-shaped string appears in a generated script/description/manifest — `review_package.py`/`canary.py`'s redaction should already prevent this; if it happens anyway, that's the trigger, not a thing to patch around in the moment.

### Promotion criteria (must ALL hold before a channel's first video goes public)
3 consecutive unlisted canaries pass full human review, all 3 show `DataState.LIVE` analytics at the 24h checkpoint, cost-per-video matches [COST_MODEL.md](COST_MODEL.md)'s estimate within 2x, zero rollback triggers fired, and `verify_promotion_co_requirements()` ([`ANALYTICS_AND_EXPERIMENTATION.md`](ANALYTICS_AND_EXPERIMENTATION.md), Phase 6) returns `authorized=True` for whatever formats the canary represents.

## Technical vs. audience canary — the distinction, enforced (Phase 12)

**Technical-validation canary** (this document, `canary.py`): proves the pipeline can generate, render, and successfully call the YouTube upload API end to end. Unlisted, single video, human-approved, never publicly discoverable, never counted as audience data. `CanaryUploadResult.reason` says so explicitly on every successful upload: *"Uploaded as unlisted for technical validation only — this does not measure audience response."*

**Audience/feed-performance canary**: a separate, later, larger question — does a V2-generated video perform, on the actual public feed, comparably to or better than the legacy pipeline's output? This requires a *public* upload, which `canary.py` cannot do (it hardcodes `privacy_status="unlisted"` with no parameter to override it) and which is explicitly outside every stop condition this mission operates under ("do not upload a public canary," "do not claim unlisted uploads validate audience response").

**These must never be conflated** — an unlisted video's view count, watch time, or any other metric is not a measurement of audience interest; an unlisted video is barely discoverable at all, so a low number means nothing and a high number (from the reviewer themselves watching it) means nothing either. `canary.py`'s analytics handling after upload sets `analytics_status=DataState.UNAVAILABLE`, not a fetched metric — no code path in this pipeline computes or reports a "canary performance" number, because doing so would produce exactly the false signal this section exists to prevent. When an audience canary is eventually authorized (separately, explicitly, outside this mission's scope), it needs its own design document and its own code path — extending `canary.py` to accept `privacy_status="public"` is a one-line change that should never be made casually, since it is the one line standing between "technical proof" and "real publish."

### No automatic production rollout
Every step above ends in a human decision point. Nothing in this system auto-promotes a canary to public, auto-enables `CANARY_MODE`, auto-triggers a batch, or auto-advances from Finance to Tech to Luxury — each transition is a separate, explicit, human-triggered action, consistent with guardrails #7/#8/#9 and this mission's stop conditions.
