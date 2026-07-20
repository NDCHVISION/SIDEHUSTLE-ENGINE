# NDCH Proof Engine V1 — System Explanation Pilot Validation Report

**Pilot:** System Explanation family, topic `se_how_banks_make_money` (finance channel)
**Branch:** `validation/scene-level-hybrid-sourcing`
**Commit:** `cf14771` (System Explanation pilot implementation)
**Workflow run:** [`v2_live_generation.yml` #29707783946](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29707783946) — `channel=finance count=1 topic_id=se_how_banks_make_money`
**Test results:** 855 passed, 0 failed (full `tests/v2/` suite — one apparent failure on a prior run was confirmed flaky/environmental via isolated re-run: 1 passed in 39.49s)
**Video ID:** `vid_e15ce902ff12` — **upload_status: pending_review**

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

## Classification

**Technically correct but editorially/visually weak — not yet validated.** The evidence grounding, cross-modal consistency, and architectural reuse (Flow Diagram module, canonical contract, Quality Gate extension) all worked exactly as designed. But the pilot cannot be called "System Explanation V1 validated" while its two most information-dense scenes render the actual payoff numbers partially unreadable. This is a real, fixable defect in the reused reveal module's layout assumptions when driven by more/longer stages over longer durations than it was originally tuned for — not a flaw in the System Explanation family concept itself.

## Recommended fix (not yet implemented, pending decision)

Constrain `_render_hook_reveal_frame()`'s vertical centering to a safe region that leaves the caption zone clear — e.g. cap the stack's centering to the frame's upper ~75% rather than the full height, matching the same "protected_text_region" concept already used elsewhere in scene planning. This is a bounded, localized fix to one function; it does not require redesigning the compositor or the locked Calculation template.
