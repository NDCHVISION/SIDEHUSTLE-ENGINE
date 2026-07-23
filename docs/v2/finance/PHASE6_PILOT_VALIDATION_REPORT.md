# NDCH Finance V2 — Phase 6 Pilot Validation Report

**Pilot:** Decision Comparison family, topic `dc_rent_vs_buy_breakeven`
**Branch:** `validation/scene-level-hybrid-sourcing`
**Commits:** `2dfab19` (Proof Architecture docs + Decision Comparison implementation), `b2f2ad6` (`--topic-id` targeting filter)
**Workflow run:** [`v2_live_generation.yml` #29662681156](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29662681156) — `channel=finance count=1 topic_id=dc_rent_vs_buy_breakeven`
**Test results:** 752 passed, 0 failed (full `tests/v2/` suite, includes all new coverage for this pilot)
**Video ID:** `vid_998fb91a5266` — **upload_status: pending_review** (not suitable for upload as-is; see Manual Assessment)

---

## Files changed

- `youtube/v2/evidence.py` — `remaining_loan_balance()`, `rent_vs_buy_breakeven()`
- `youtube/v2/finance_graphics.py` — `render_decision_comparison_clip()` + 3 comparison-spec functions; `_format_value` negative-sign fix
- `youtube/v2/quality_gate.py` — `comparison_winner_matches_canonical_source`, `breakeven_marker_matches_canonical_source`
- `youtube/v2/visual_director.py`, `youtube/v2/live_generation.py`, `youtube/v2/dry_run.py`, `youtube/v2/live_run.py` — wiring
- `.github/workflows/v2_live_generation.yml` — `topic_id` dispatch input
- `docs/v2/finance/*.md` (5 files) — Phase 1–5 architecture docs
- `youtube/v2/templates/finance_proof_architecture.py` — machine-readable config
- Tests: `test_evidence.py`, `test_finance_graphics.py`, `test_quality_gate.py`, `test_visual_director.py`, `test_live_run.py`

## Evidence brief (real, computed)

Assumptions: $1,900/mo rent (3.5%/yr growth), $350,000 home, 20% down, 6.5% 30-yr mortgage, 2%/yr property tax+insurance+maintenance, 3.5%/yr appreciation, renter invests savings at 6%/yr.

| Claim | Computed |
|---|---|
| 30-year rent net cost | $585,459 |
| 30-year buy net cost | -$54,753 (a net gain) |
| Break-even year | **12** |

All three `check_calculation()` checks passed at 0% difference (claim IS the computed value — same discipline as the locked Calculation template).

## Proof modules used

Comparison Panel, Cumulative Cost Line, Break-Even Marker (all three, in one "proof" scene) + reused Payoff Card, Attention-Reset Scene, Brand-Close Scene.

## Quality Gate

**Passed** (0 reject-severity failures, including both new Decision Comparison checks). 2 warnings routed to human review: `duration_valid` (45.2s vs. 45.0s target ceiling) and `hook_score_threshold` (4.0/10, below the 6.0 channel minimum). Cost: $0.0744. Render time: 992s.

## Manual Assessment — two real defects found

**This is why `upload_status` is `pending_review`, not `approved` for publishing.** Both survived because the Quality Gate validates the *graphic's* internal consistency, not the narration's.

### 1. Narration contradicts the graphic (critical)

The script claims **"it takes around 7 to 10 years for home ownership to surpass renting"** and fabricates an unrelated example ("contribute fifty thousand over ten years, compounding might add another sixty thousand") — while the graphic on screen simultaneously and correctly shows **BREAK-EVEN: YEAR 12** and the real $585,459 / -$54,753 totals. A viewer sees two different numbers for the same claim in the same video.

**Root cause:** `ScriptPrompt.evidence_summary` (`live_generation.py:653`) falls back to the topic's plain description (`topic["text"]`) whenever a topic dict doesn't set `evidence_summary` — and **no Finance topic ever has**, including `compound_100mo_20yr`. That topic's text happens to already state its own inputs ("$100/month... 20 years... 7%"), so GPT-4o's own arithmetic usually lands close. Decision Comparison's topic text ("at what year does buying actually beat renting") gives the model no numbers at all, so it invents plausible-sounding ones. **This is a pre-existing pipeline gap, not something new to this family** — it was simply invisible until a topic came along whose description doesn't already contain its own answer.

**Fix (not made in this pass, per the mission's stop condition):** thread each topic's real computed numbers into `evidence_summary` before script generation — for this pilot, something like `"Real computed answer: buying breaks even with renting in year 12 (30yr rent cost $585,459 vs. buy net cost -$54,753, under stated assumptions)."` This is a small, targeted, low-risk fix and should be the first item addressed before any further Finance format work.

### 2. Text-agnostic supporting visuals rule violated (real, footage-provider-dependent)

The hook scene's background footage (query: *"calendar pages turning close up"*) returned real Pexels footage showing a calendar with visible multi-language day-of-week labels ("Donnerstag / Jeudi / Jueves / Giovedì / Donderdag"). This is the exact defect class (visible writing/culturally-specific text in supporting footage) the 2026-07-17 Text-Agnostic Supporting Visuals rule was created to prevent — that rule's exclusion-term list has no term for "calendar with visible day labels," so this specific case slipped through. The query pool itself is inherited unchanged from the locked Calculation template (`_HOOK_ATMOSPHERIC_QUERIES`); this is a latent risk in the existing pool, exposed by drawing a new random candidate on this render, not something Decision Comparison introduced.

**Fix (not made in this pass):** add exclusion terms (`"calendar with visible dates"`, `"day of week labels"`, `"multilingual calendar"`) and/or replace `"calendar pages turning close up"` with a query less likely to surface a labeled desk calendar.

### What worked correctly

- Every real computed number shown on screen (hook, proof, payoff) was exactly correct and internally consistent — the Comparison Panel, Cumulative Cost Line, and Break-Even Marker modules render precisely as designed, confirmed by direct frame extraction.
- The winner color (Telemetry Gold on BUYING, the actual lower-cost option) was correctly derived, not asserted.
- Negative-value formatting (`-$54,753`, not `$-54,753`) rendered correctly in production, confirming the `_format_value` fix.
- Scene fulfillment: all 6 scenes confirmed present in the rendered output (100%).
- Caption safe-zone system: 33/33 chunks rendered with no overflow.
- No affiliate/referral content; text-agnostic rule held for every scene *except* the one instance above.

## Cross-channel reuse notes

The Comparison Panel / Cumulative Cost Line / Break-Even Marker shape is directly reusable for Tech ("buy vs. subscribe") and Luxury ("lease vs. own") with zero new rendering code — only new topic-specific series data, matching the reuse case made in `FINANCE_FORMAT_COMPARISON.md`.

## Remaining blockers before a third Finance format

1. **(Priority 1)** Thread real computed numbers into `ScriptPrompt.evidence_summary` for every Finance topic, not just future ones — this defect is latent in the existing Calculation pilot too, just harder to notice.
2. Tighten the hook/reset atmospheric query pool's exclusion list against visible calendar text.
3. Everything already listed in `FINANCE_CADENCE_CAPACITY.md` (CTA variation, publication spacing, analytics dashboard, rejection-rate data, human-review-burden model) — none of that changed by validating this second family.
4. No third family should be attempted until item 1 is fixed and re-validated — a numerical-integrity gap between narration and graphic is precisely the defect class this whole architecture exists to prevent.
