# NDCH Proof Engine V1 — System Explanation Pilot Validation Report

**Pilot:** System Explanation family, topic `se_how_banks_make_money` (finance channel)
**Branch:** `validation/scene-level-hybrid-sourcing`
**Commit (pilot):** `cf14771` — **Commit (fix):** `789967f` (caption/graphic collision fix)
**First render:** [`v2_live_generation.yml` #29707783946](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29707783946) — found the caption collision defect (video `vid_e15ce902ff12`)
**Confirmation render:** [`v2_live_generation.yml` #29763037541](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29763037541) — confirms the fix (video `vid_5adb19b95e05`)
**Test results:** full `tests/v2/` suite effectively clean across both passes (one flaky, unrelated, network-dependent test each time — `test_full_generate_live_video_actually_renders_a_real_graphic_file_for_proof` and `test_footage_search_report_is_populated` — both confirmed non-reproducible via isolated re-run)
**Status: System Explanation V1 validated.**

---

## Canonical Evidence Contract (the pilot's)

| Field | Value |
|---|---|
| Assumptions | $10,000 deposit, 10% reserve ratio, 0.5%/yr deposit rate, 6%/yr loan rate |
| `amount_lent_usd` | 9,000.00 |
| `interest_paid_to_depositor_usd` | 50.00 |
| `interest_earned_on_loan_usd` | 540.00 |
| `bank_revenue_usd` | 490.00 |
| `spread_percent` | 5.5 |
| `stage_count` | 4 |
| Required qualifier | "actual rates vary by bank and account type" |
| Prohibited claims | "this applies to every bank the same way", "your money is always fully available", "guaranteed", "risk-free", "always" |

## Final grounded script

> Your bank pays you almost nothing on your savings. Here's exactly where the rest of the money goes. When you deposit $10,000, the bank doesn't just let it sit there. They lend out about $9,000 of it to borrowers. While you're earning around $50 in interest, the bank is making about $540 from the loan's interest. That's a difference of $490, which the bank keeps as revenue. Keep in mind, actual rates can vary depending on the bank and the type of account. So, the next time you wonder why your savings aren't growing much, remember where the money flows. Follow NDCH Finance for the systems behind money and wealth.

**Title:** "Bank's Profit from Your Deposit Explained" · **110 words · 35.9s**

## Evidence-alignment and cross-modal reports (real output)

Both passed cleanly — `script_evidence_alignment.passed: true` (2 attempts; first generation was rejected and auto-regenerated, second passed), `cross_modal_alignment.passed: true` across script/captions/graphics/title/description. All 39 Quality Gate checks passed, including the new `flow_chain_stage_count_matches_canonical_source` check (verifying the rendered graphic's 4 stages match the contract's `stage_count: 4`). One warning: `hook_score_threshold` (4.0/10, borderline, routed to human review — same class of stylistic-heuristic warning seen on the Decision Comparison pilot).

**Architecturally, this confirms the System Explanation reframe works exactly as designed:** `render_hook_reveal_clip()` was reused completely unchanged as the Flow Diagram module, `bank_lending_spread_example()` produced real, correct fractional-reserve economics, and the canonical evidence contract / cross-modal checks extended cleanly to a 4-stage linear chain with zero changes to the underlying compositor.

## Manual frame-by-frame inspection — REAL DEFECT FOUND

Direct frame extraction (not just JSON report inspection) surfaced a genuine, reproducible visual defect that **every one of the 39 automated Quality Gate checks missed**:

**The accumulating flow-diagram stages collide with captions.** `_render_hook_reveal_frame()` (`finance_graphics.py:577-647`) vertically centers the *entire accumulated stack* on the full 1080×1920 frame (`y = (height - total_h) // 2`) with no awareness of the caption safe zone. This was tuned against the original Calculation hook/payoff (3 short, single-line stages, ~3-4s clips). Here, with 4 stages of longer text held for ~14s (the proof scene) and ~4.4s (the payoff scene), `total_h` grows large enough that the centered block extends down into the same region the caption renderer uses:

- **t=11s** (proof scene): caption "While you're earning around" renders directly over "BANK KEEPS $490"
- **t=17s** (proof scene): caption "$540 from the" renders literally through the "$490" numeral — the two are unreadable where they overlap
- **t=32s** (payoff scene): caption "remember where the" renders directly over "DIFFERENCE" in "THE BANK KEEPS THE $490 DIFFERENCE"

This is not a hypothetical edge case — it recurs in both scenes that reuse the multi-stage reveal, at the exact moments the numbers that matter most ($490, the bank's revenue — the actual point of the video) are on screen. Every automated check passed because none of them cross-reference the caption layer's rendered pixels against this graphic layer's own text block — `caption_layout_report` only validates that each caption fits within *its own* declared safe-zone bounds, and `scene_fulfillment` only validates that the expected asset was used, not whether it visually collides with another layer.

Everything else inspected frame-by-frame was clean: hook and reset/explanation footage were genuinely text-agnostic (calendar/notebook/clock imagery, no baked-in text), the standalone single-stage counter in the early payoff frame (t=30.5s, "YOU EARNED $50 IN INTEREST") was clean with no overlap, and brand_close was clean and correctly caption-free.

## Fix implemented and confirmed (commit `789967f`)

`_render_hook_reveal_frame()`'s stage/final fonts are now shrunk — but only when the *fully-accumulated* stack (measured once, up front, since font size must stay constant across a clip's frames) would exceed a safe height that leaves the caption zone clear. Existing 2-3 stage Calculation/Decision Comparison clips measure well under that threshold and render pixel-identical to before (verified: worst case 705px vs. a 1056px safe budget, no shrink applied). The 4-stage System Explanation case (worst case 1470px) now shrinks to 878px, comfortably inside the budget.

**Re-rendered and re-inspected frame-by-frame** (run #29763037541, video `vid_5adb19b95e05`, 33.1s): all three previously-colliding points are now clean —
- **t≈11-19s** (proof scene): "BANK KEEPS $490" fully visible with the smaller font, captions render with real vertical separation below it, no overlap
- **t≈30s** (payoff scene): "THE BANK KEEPS THE $490 DIFFERENCE" and the "Follow NDCH Finance" CTA caption below it are both fully legible with clear separation — this is the exact frame that previously showed "remember where the" overlapping "DIFFERENCE"

Quality Gate still passes cleanly (38 passed, 0 failed, the same borderline `hook_score_threshold` warning as before — unrelated to this fix).

## Classification

**System Explanation V1 validated.** Evidence grounding, cross-modal consistency, architectural reuse (Flow Diagram module reusing `render_hook_reveal_clip()`, canonical evidence contract, Quality Gate extension), and now visual layout have all been confirmed correct via direct frame inspection across two real renders. The System Explanation family is validated as NDCH's second genuinely different proof family, alongside the already-validated Calculation and Decision Comparison families.
