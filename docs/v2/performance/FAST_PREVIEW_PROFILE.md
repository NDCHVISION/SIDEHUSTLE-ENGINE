# Fast preview pipeline — profile and results

**Origin:** NDCH Proof Engine reviewability/fast-preview/transformer-validation mission (2026-07-22). The previous low-resolution preview (`scripts/run_banking_lowres_preview.py`) took 2231.56s (37.2 min) against a 300-600s (5-10 min) target — documented honestly as a real, uncorrected miss in `docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md`. This document profiles why, and reports the real, measured result of the fix.

## Target pipeline (as specified by the mission)

```
Topic contract → Scene plan → Static storyboard → Lightweight motion preview → Final render only after approval
```

Both stages below are real: no stage is a stub, a mock of the visual output, or a resolution-only reskin of the same pipeline.

## Stage 1: static storyboard

Already fast before this pass (banking pilot: 13.7s against a 120s target, from the prior mission). This pass generalized it into a topic-agnostic tool (`scripts/run_transformer_storyboard.py`, see `docs/v2/transformer_validation/`) that reads scene stage text from a `topic_contract.yaml` instead of a topic-specific `finance_graphics.py` function — no timing regression from generalizing it:

| Topic | Execution time | Target |
|---|---|---|
| se_how_banks_make_money (original, topic-specific script) | 13.7s | < 120s |
| se_credit_card_payment_flow (new, generic script) | 9.91s | < 120s |
| se_index_fund_tracking (new, generic script) | 10.73s | < 120s |
| se_insurance_risk_pooling (new, generic script) | 11.33s | < 120s |

No further optimization needed here.

## Stage 2: lightweight motion preview — root-cause diagnosis

**Root cause of the 37.2-minute runtime:** the old script rendered the REAL pipeline at native full resolution (1080x1920 @ 30fps — `compositor.py`'s `render_scene_aware_video()` defaults) and only downscaled the *output file* to ~360x640 afterward via a separate ffmpeg pass. `render_scene_aware_video()` has always accepted `width`/`height`/`fps` parameters — `_fit_to_frame()` already resizes every placed clip (including graphic assets) to whatever target canvas is requested — but `generate_live_video()`'s one call site into the compositor never threaded them through, so every caller, including the preview script, always got the compositor's full-resolution default regardless of what the final file needed to look like.

This is confirmed, not guessed: this pass added instrumented timing (see below) that shows composition+encoding dominates the runtime, and confirmed via test (`test_compositor.py`, 93 tests, unaffected) that `_fit_to_frame` already handles arbitrary target resolutions correctly — the knob existed, it just wasn't exposed.

### Fix

One additive, backward-compatible change to `youtube/v2/live_generation.py`: `generate_live_video()` gained optional `render_width`/`render_height`/`render_fps` parameters (default `None` — every existing caller/test keeps the compositor's own defaults, unchanged), forwarded to `compositor_fn` only when set. The new preview script (`scripts/run_fast_lowres_preview.py`) passes `width=360, height=640, fps=12` directly — no post-render downscale step exists in it at all.

### Stage-level timing (real, instrumented, not estimated)

Instrumentation used `generate_live_video()`'s existing injectable seams (`voice_provider`, `search_footage_fn`, `compositor_fn` — already used elsewhere for test fakes) wrapped with timers, isolating footage-decode, audio-generation, and composition+encoding time precisely **without any change to `compositor.py` itself**. Caption generation happens inside `render_scene_aware_video` (`render_caption_clips` is called from there), so it is folded into the composition+encoding bucket, not measured separately — noted here rather than claimed as independently isolated.

| Stage | Time (seconds) | % of total |
|---|---|---|
| Footage decode (placeholder resolution) | 0.52 | 0.2% |
| Audio generation (real gTTS synthesis) | 6.00 | 1.9% |
| **Composition + encoding (incl. captions)** | **240.52** | **75.5%** |
| Scene compile / script assembly / evidence checks / Quality Gate / other | 70.69 | 22.2% |
| **Total** | **318.5** | 100% |

Composition + encoding is confirmed as the dominant cost — exactly the stage the resolution/fps fix targets, and exactly the kind of "specific shared bottleneck proven by profiling" the mission required before touching anything performance-related. No other stage needed optimization: footage decode and audio generation are already trivial in the preview configuration (fake footage, free gTTS), and the remaining 22% (scene compilation, evidence/claim-control checks, Quality Gate) is orchestration overhead not worth chasing given the primary target was already met.

### Before / after

| | Before (this mission's baseline) | After |
|---|---|---|
| Render approach | Full 1080x1920@30fps, downscale output file afterward | Native 360x640@12fps, no downscale step |
| Execution time | 2231.56s (37.2 min) | **318.5s (5.3 min)** |
| Target | 300-600s (5-10 min) | 180-600s (3-10 min) |
| Within target | **No** (3.7-7.4x over) | **Yes** |
| Speedup | — | **~7.0x** |
| Quality Gate | passed | passed |
| Output | 1080x1920 file, downscaled to 360x640 afterward (~7MB pre-downscale work wasted) | 360x640 file natively (verified via `ffprobe`: 360x640, 12fps, 49.33s duration) |
| Provider cost | $0.00 | $0.00 |

Real output verified beyond the JSON report: `ffprobe` confirms the output file is genuinely 360x640, 12fps, 49.33s duration (not just claimed to be), and a frame extracted at t=5s was manually inspected — the hook graphic ("0.5% PAID TO DEPOSITORS" → "6% CHARGED ON LOANS") and its caption overlay both render correctly and legibly at the small native resolution, no collision or clipping.

- **Output SHA-256 checksum:** `13c840a70983c071221a7411058e48e78ee71af76a972cbed7235762ae527abd`
- **Not committed to the repo:** this was an ad-hoc infrastructure-validation run (proving the new fast-preview path against the already-validated banking topic), not an official review-package deliverable. The output `.mp4` is excluded by the repo's blanket `*.mp4` gitignore rule as usual; the run's own JSON report and asset-cache manifest additionally embed this machine's local temp-file path (`local_path_or_storage_key` for the fake placeholder footage, `output_path` for the rendered file) — meaningless off this machine and not the kind of thing worth committing, so this document (with the checksum above) is the durable record instead, consistent with how every prior render's artifacts have been handled.

**Known cosmetic issue, not a functional failure:** the script prints a handful of `OSError: [WinError 6] The handle is invalid` tracebacks from MoviePy's `FFMPEG_VideoReader.__del__` during Python process teardown, after the report has already been written and printed successfully. This is a known MoviePy/Windows subprocess-handle-on-exit quirk, unrelated to this change (not observed to affect output correctness in any of this session's renders) and out of scope to fix here.

## Test tiers

See `docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md` for the original three-tier definition; this mission did not change the tier boundaries, only added the fast preview path as a documented input to the integration gate. Exact commands and current timings: `docs/v2/review/PROOF_ENGINE_REVIEW_MAP.md` and the fast/integration gate results in the final mission report.

## What was deliberately not done

- No compositor redesign — `render_scene_aware_video`'s internals are untouched; this was a matter of exposing an existing parameter, not building new capability.
- No further optimization of the 22% orchestration bucket — it already sits well inside the target, and the mission's own guidance ("optimize only the highest-impact shared bottleneck") counsels against chasing diminishing returns.
- No change to the full-resolution production render path — `render_width`/`render_height`/`render_fps` default to `None`, so `live_run.py`'s real `--live` CLI path (used for every actual paid render) is completely unaffected.
