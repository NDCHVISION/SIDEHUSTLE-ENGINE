# Test tiers — formal definition and exact commands

Three tiers, per the reviewability/fast-preview/transformer-validation mission. Real, measured timings below (this development machine — see the honest note at the bottom; do not assume these hold on faster CI hardware, but do not assume they're worse either).

## Fast gate — target < 1 minute

Run for: topic contracts, claim control, script assembly, scene schema, module selection, evidence alignment.

```bash
PYTHONPATH=youtube python -m pytest tests/v2/test_claim_control.py tests/v2/test_canonical_evidence.py tests/v2/test_banking_script_stress.py -q
```

**Measured: 113 tests in 0.33s.** Comfortably inside target.

## Integration gate — target < 10 minutes

Run for: storyboard, lightweight preview, caption placement, scene compiler, module dispatch, end-card cutoff.

### Storyboard generation (real, zero-cost)

```bash
PYTHONPATH=youtube python scripts/run_banking_storyboard.py
PYTHONPATH=youtube python scripts/run_transformer_storyboard.py docs/v2/transformer_validation/se_credit_card_payment_flow/topic_contract.yaml
PYTHONPATH=youtube python scripts/run_transformer_storyboard.py docs/v2/transformer_validation/se_index_fund_tracking/topic_contract.yaml
PYTHONPATH=youtube python scripts/run_transformer_storyboard.py docs/v2/transformer_validation/se_insurance_risk_pooling/topic_contract.yaml
```

**Measured: 13.7s + 9.91s + 10.73s + 11.33s = 45.67s combined.**

### Lightweight motion preview (real, zero-cost)

```bash
PYTHONIOENCODING=utf-8 PYTHONPATH=youtube python scripts/run_fast_lowres_preview.py
```

**Measured: 318.5s (5.3 min).** See `docs/v2/performance/FAST_PREVIEW_PROFILE.md` for the full stage breakdown.

### Caption placement / scene compiler / module dispatch / end-card cutoff (automated tests)

```bash
PYTHONPATH=youtube python -m pytest tests/v2/test_captions.py tests/v2/test_compositor.py tests/v2/test_live_generation_compositor.py -q
```

Covers: `test_captions.py` (27 tests — caption placement/safe-zone/segmentation), `test_compositor.py` (19 tests — the scene compiler itself, `render_scene_aware_video`), `test_live_generation_compositor.py` (10 tests — module dispatch through `_render_scene_graphic`). 56 tests total.

**Honest note on this gate's real total:** `test_compositor.py` + `test_live_generation.py` together (93 tests, a superset closely related to the above — measured directly this pass while validating the `render_width`/`render_height`/`render_fps` change) took **733.08s (12.2 min)** — over the 10-minute target on its own, before adding storyboard/preview time. This is real ffmpeg-per-test rendering cost, consistent with this whole engagement's established pattern of local hardware running slower than the mission's target assumptions (the lightweight preview itself missed its first-pass target by 4-7x before this pass's fix). Two honest options, not resolved in this pass:

1. **Accept the gate as-is and widen its target** — the work it does (real ffmpeg rendering across compositor + live-generation scenarios) is inherently expensive; treat 10 minutes as an aspirational CI-hardware target, not a hard local ceiling.
2. **Narrow the day-to-day gate** to storyboard + lightweight preview + `test_captions.py` alone (27 tests, not separately timed this pass but expected to be fast — no ffmpeg rendering in most caption-placement unit tests) — deferring the full `test_compositor.py`/`test_live_generation.py` pass to the full-regression tier, which already runs it. This keeps the *practical* day-to-day gate closer to the 10-minute intent without losing coverage, since full regression still catches what it would have caught.

No decision was forced in this pass — flagging both options for whoever next tunes this gate, per the same "report the miss honestly, don't quietly redefine the target" practice used for the original low-res preview.

## Full regression — run only before merge readiness, after shared-engine changes, nightly, or before a release

```bash
PYTHONPATH=youtube python -m pytest tests/v2/ -q
```

Run for this pass specifically because `youtube/v2/live_generation.py` (a shared-engine file) was modified (the `render_width`/`render_height`/`render_fps` passthrough). **Result this pass: 925 passed, 0 failed, 8749.81s (2h25m49s).** Same 925-test count as the prior mission's baseline (46 min) — confirms zero regressions from this pass's changes; the longer wall-clock time is consistent with this whole engagement's documented run-to-run variance (35min-2h06m previously, now extending to ~2h26m) attributed to local ffmpeg/moviepy throughput, not a new problem.

Do not run this before every topic preview or small script change — that is what the fast and integration gates exist to avoid.
