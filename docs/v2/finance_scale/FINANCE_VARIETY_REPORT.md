# Finance Variety Report

**Method:** measured against the 30 real storyboards generated in Phase 4 (`docs/v2/finance_scale/VARIETY_STRESS_TEST_RAW.json` + the actual rendered PNG frames), judged by inspecting real storyboard structure — not by comparing topic titles.

## Headline finding: repetition is total at the layout level, zero at the content level

**Within each proof family, scene sequence and renderer-function usage are 100% identical across all 10 sampled topics — by design, not by accident:**

| Family | Distinct scene sequences (of 10 topics) | Distinct renderer-function sets |
|---|---|---|
| Calculation | 1 | 1 (`render_hook_reveal_clip`, `render_counter_clip`, `render_brand_close_clip`) |
| Decision Comparison | 1 | 1 (`render_hook_reveal_clip`, `render_decision_comparison_clip`, `render_brand_close_clip`) |
| System Explanation | 1 | 1 (`render_hook_reveal_clip`, `render_brand_close_clip`) |

This is the locked scene grammar working as intended (Calculation's grammar has been explicitly locked since the master-template pass) — it is not a bug. But it means every diversity claim below is about *content* (words, numbers, specific facts), never about *layout, composition, chart type, or color scheme*, which are constant within a family by construction.

**Visual confirmation, not just structural inference:** `calc_compound_growth_variant_roth`'s proof frame (`storyboards/calc_compound_growth_variant_roth/storyboard/2_proof.png`) and the locked pilot `compound_100mo_20yr`'s proof frame are pixel-layout-identical — same bordered box, same three-line hierarchy, same color assignment (bone-white contribution line, gold growth/balance lines) — differing only in the numbers ($108,000/$339,108/$447,108 vs. $24,000/$28,093/$52,093). Confirmed by direct visual inspection of both PNGs, not assumed from the shared renderer-function name.

## What IS diverse: zero exact duplicate hook text across all 30 topics

Every one of the 30 topics' hook-stage text is lexically unique — confirmed programmatically (`Counter` over all 30 hook-stage tuples finds zero groups with more than one member). The specific facts, numbers, and framings genuinely differ topic to topic even where the visual shell doesn't.

## Similarity-flagged pairs, checked against real output

Phase 2 pre-flagged 49 `similarity_risk` relationships across the 102-topic universe. 15 of those pairs happened to land with *both* topics in this 30-sample, letting the flag be checked against real rendered structure instead of a title-level guess:

| Pair | Family | Verdict |
|---|---|---|
| `compound_100mo_20yr` ↔ `calc_compound_growth_variant_roth` | Calculation | **Confirmed high similarity** — identical layout, same mechanism (recurring contribution + compounding), different numbers/account framing only. |
| `compound_100mo_20yr` ↔ `calc_lump_sum_vs_dca_growth` | Calculation | **Partially confirmed** — same visual layout, but the underlying input shape genuinely differs (recurring contribution vs. one-time deposit), a real structural distinction the flag doesn't fully capture. |
| `compound_100mo_20yr` ↔ `calc_retirement_contribution_gap` | Calculation | **Not confirmed as strongly as flagged** — the gap topic uses a single-value counter (no contributions/growth split after this pass's fix), a visibly different frame shape from the pilot's three-line equation. |
| `calc_mortgage_amortization` ↔ `calc_debt_payoff_timeline` | Calculation | **Confirmed high similarity** — same paid-off/still-owed layout, same math primitive (`remaining_loan_balance`), different loan type/scale only. |
| `dc_rent_vs_buy_breakeven` ↔ `dc_lease_vs_own_vehicle` | Decision Comparison | **Confirmed high similarity** — same comparison-panel-plus-cost-line-plus-breakeven-marker shape; this is Decision Comparison's *only* available shape, so any two topics in this family will always look this similar. |
| `dc_rent_vs_buy_breakeven` ↔ `dc_pay_debt_vs_invest` / `dc_subscription_vs_ownership` | Decision Comparison | Same verdict as above — the flag is really flagging "same family," which is unavoidable until Decision Comparison gets a second scene grammar. |
| `se_how_banks_make_money` ↔ `se_credit_card_interest_compounding` / `se_fed_funds_rate_transmission` | System Explanation | **Confirmed topical similarity** (all interest/rate-mechanism topics) but **visually distinct stage content** — genuinely different actor/flow content, not a near-duplicate. |
| `se_credit_card_payment_flow` ↔ `se_ach_transfer_mechanism` / `se_dividend_flow_mechanism` | System Explanation | **Confirmed topical similarity** (all payment/settlement-flow topics) but **visually distinct** — different named actors and different mechanism steps each time. |

**Reading across all 15:** the similarity flag is most predictive within Calculation and Decision Comparison (where it's really detecting "same family, therefore same layout" — unavoidable today) and least predictive within System Explanation (where topical closeness doesn't translate to visual sameness, because the stage content genuinely varies).

## Where repetition becomes noticeable

Based on the above, repetition would become noticeable to a real viewer at two different speeds:

- **Within Calculation or Decision Comparison specifically: fast — after 2-3 videos in a row.** Every topic in either family shares one visual shell; only the words and numbers change. Watching several Calculation videos back to back would read as "the same video with different numbers," which is an honest, real risk this audit is not going to understate.
- **Within System Explanation: slower.** The stacked-reveal shell is shared, but stage content (actors, steps, framing) varies enough that adjacent videos don't read as reskins of each other, even on similarity-flagged topics.
- **Across families: essentially never from this sample.** Calculation's bordered equation box, Decision Comparison's two-line chart, and System Explanation's stacked arrow-chain are visually unmistakable from each other. A feed alternating families would not read as repetitive from this evidence.

## Which proof families have enough variety (as currently implemented)

- **System Explanation: currently the most varied family**, because its content (which actors, how many flow steps, what the qualification says) does the diversity work, not just the numbers.
- **Calculation: least varied at the visual-shell level.** Every topic is the same bordered three-line (or single-line) equation reveal. Diversity here is entirely in the topic selection and numbers, not the frame.
- **Decision Comparison: same limitation as Calculation** — one comparison-panel-plus-chart shape for every topic.

## Which modules are overused

`render_hook_reveal_clip` is used by every single one of the 30 sampled topics (it is the hook-scene renderer for all three families, plus the payoff-scene renderer for Calculation and Decision Comparison, plus every scene of System Explanation except brand_close). This is not necessarily a problem — the module is genuinely generic and correctly reused rather than reimplemented — but it means any single defect or staleness in this one function's visual treatment would be felt across the entire Finance channel, not just one family. Phase 6 addresses what would meaningfully diversify the *shell*, not just the content, per family.

## Caption density, footage role, color emphasis — explicitly not claimed

The mission asked this phase to capture caption density, footage role, and background-asset repetition per storyboard. Storyboard-only renders (this phase's entire output) have no caption layer and no footage layer at all — those only exist in the full `generate_live_video()` pipeline, not in the `render_hook_reveal_clip`/`render_counter_clip`/`render_decision_comparison_clip` calls this phase uses directly. Rather than fabricate a plausible-sounding value for a property that literally doesn't exist at this pipeline stage, `VARIETY_STRESS_TEST_RAW.json` records `"N/A — storyboard-only render, no caption/footage layer at this stage"` for every topic. A real measurement of caption density and footage/background-asset repetition would require a lightweight-preview-tier render (`scripts/run_fast_lowres_preview.py`, ~5 min/topic) for a meaningful sample — not done in this pass, consistent with the mission's storyboard-only scope for the 30-topic sample.
