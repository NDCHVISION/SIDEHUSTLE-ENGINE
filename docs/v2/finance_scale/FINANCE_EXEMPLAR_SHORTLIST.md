# Finance Exemplar Shortlist

Six topics selected from the 30 real storyboards generated in Phase 4, on: audience value, factual defensibility, proof clarity, visual distinctiveness, broad Finance positioning, low similarity to each other, automation suitability, evergreen value. **Not rendered** — contracts, module maps, and scene plans only, per the mission's explicit no-render instruction for this phase. Full contracts already exist and are real (generated and storyboarded in Phase 4): `docs/v2/finance_scale/storyboards/<topic_id>/topic_contract.yaml`.

The three existing production pilots (`compound_100mo_20yr`, `dc_rent_vs_buy_breakeven`, `se_how_banks_make_money`) were deliberately excluded from selection — they are already validated and live; this shortlist identifies the *next* six topics worth promoting toward the same status, not the ones already there.

## Calculation

### 1. `calc_mortgage_amortization`

- **Why selected:** activates two of `evidence.py`'s real, currently-dormant math primitives (`loan_payment`, `remaining_loan_balance`) with zero new code — the single most direct way to convert Phase 1's "dormant capability" finding into an actual second Calculation topic. Broadest possible audience relevance (most adults either have or will have a mortgage). Evergreen — mortgage amortization math doesn't change with tax law or policy.
- **Module map:** `render_hook_reveal_clip` (hook, payoff) + `render_counter_clip` (proof) + `render_brand_close_clip` — identical module set to the locked pilot, zero new renderer code.
- **Scene plan:** hook (`$350,000 MORTGAGE` → `5 YEARS OF PAYMENTS`) → proof (ORIGINAL LOAN AMOUNT $350,000 = Principal paid off $22,362 + Still owed $327,638 — the paid-off/still-owed framing fixed during Phase 4 after catching a real labeling defect in the growth-accumulation template) → payoff (MONTHLY PAYMENT $2,212 / STILL OWED $327,638) → brand_close.
- **Expected proof difference from the pilot:** a paid-off/still-owed part-to-whole split instead of a contributions/growth split — same renderer, different real-world relationship, proving the module generalizes beyond pure growth stories.
- **Expected visual difference:** none at the shell level (Phase 5's finding applies) — the differentiation is entirely in the specific numbers and framing text.

### 2. `calc_emergency_fund_runway`

- **Why selected:** the lowest-factual-risk topic in the entire 102-topic universe tier that still has real audience value — pure division, no compounding assumption, no rate assumption, nothing to get wrong. Deliberately chosen as a *structural* contrast to `calc_mortgage_amortization` (division vs. amortization math) to keep the pair's mutual similarity low.
- **Module map:** `render_hook_reveal_clip` (hook, payoff) + `render_counter_clip` (proof, single-value, no contributions/growth split) + `render_brand_close_clip`.
- **Scene plan:** hook (`$18,000 SAVED` → `$3,600/MONTH ESSENTIALS`) → proof (MONTHS OF RUNWAY: 5.0) → payoff (MONTHS OF RUNWAY / 5.0) → brand_close.
- **Expected proof difference:** a single-value counter, not a three-line equation — proves the same renderer function degrades gracefully to a simpler shape when the topic doesn't need the fuller split.
- **Expected visual difference:** visually the simplest frame of all six exemplars — fewer lines on screen, which is itself a useful variety data point for a future viewer-facing A/B comparison.

## Decision Comparison

### 3. `dc_15yr_vs_30yr_mortgage`

- **Why selected:** the clearest possible visual proof in the entire 30-topic sample — the cumulative-cost-line chart's two diverging curves make the total-interest gap ($264,776 on a $350,000 loan, computed via real `loan_payment()` calls at both terms) immediately legible without narration. Broad audience relevance, pairs naturally with `calc_mortgage_amortization` above without being redundant (one teaches the paydown mechanism, the other teaches the term-choice tradeoff).
- **Module map:** `render_hook_reveal_clip` (hook, payoff) + `render_decision_comparison_clip` (proof — comparison panel + cumulative cost line, no breakeven marker since 15-year is strictly cheaper in total interest, not a crossover case) + `render_brand_close_clip`.
- **Scene plan:** hook (`SAME $350,000 LOAN` → `TWO DIFFERENT TERMS`) → proof (15-YEAR vs. 30-YEAR cumulative payment lines over 5 illustrative years) → payoff (TOTAL INTEREST GAP: $264,776) → brand_close.
- **Expected proof difference from `dc_rent_vs_buy_breakeven`:** no breakeven marker at all — this is a "one option is simply better on this dimension" comparison, not a crossover comparison, proving the same renderer handles both shapes (an optional parameter, not a new code path).
- **Expected visual difference:** two steadily diverging lines (no crossover point highlighted) vs. the pilot's converging-then-crossing lines — genuinely different chart shape from the same function.

### 4. `dc_avalanche_vs_snowball`

- **Why selected:** the only Decision Comparison exemplar with essentially zero factual risk (no rate predictions, no return assumptions — purely "which order minimizes total interest" arithmetic) and the domain (debt payoff strategy) is structurally distinct from mortgage-term choice, keeping this pair's mutual similarity low. High audience value — debt payoff strategy content performs consistently well across the personal-finance content category generally.
- **Module map:** identical set to exemplar 3 — `render_hook_reveal_clip`, `render_decision_comparison_clip`, `render_brand_close_clip`.
- **Scene plan:** hook (`SAME DEBT` → `TWO DIFFERENT PAYOFF ORDERS`) → proof (avalanche vs. snowball cumulative-interest-paid lines) → payoff (AVALANCHE SAVES / $60 IN TOTAL INTEREST) → brand_close.
- **Expected proof difference:** both series converge to nearly the same total (the real point of this topic — the two strategies are closer than people assume) rather than diverging sharply, a third distinct chart shape.
- **Expected visual difference:** two nearly-parallel lines, visually the "quietest" comparison of the three Decision Comparison topics generated this pass — deliberately included to test whether the renderer still produces a legible proof when the underlying numbers are genuinely close (they do — the panel's final totals still make the small gap readable even when the chart lines nearly overlap).

## System Explanation

### 5. `se_credit_card_payment_flow`

- **Why selected:** the broadest possible System Explanation audience (everyone with a card) and the most mature "next" topic outside the pilot — already carries a full design-time `claim_control_map.json` and `evidence_brief.md` from the prior transformer-validation mission, meaning promotion to a live topic needs only data-layer wiring (per Phase 3's "what expressible-with-configuration actually requires"), not fresh evidence research from zero.
- **Module map:** `render_hook_reveal_clip` for every scene (hook, mechanism, payoff, qualification) + `render_brand_close_clip` — zero new renderer code, confirmed in the prior transformer-validation mission and unchanged since.
- **Scene plan:** hook (`PAYMENT FEELS INSTANT` → `FIVE PARTIES ARE INVOLVED`) → mechanism (merchant → acquiring bank → card network → issuing bank) → payoff (authorization in seconds / settlement in 1-3 business days) → qualification (fee paid by the merchant / rate varies by card + processor) → brand_close.
- **Expected proof difference from the banking pilot:** a sequential actor-chain (fixed order, five named parties) instead of banking's pooled-funding-plus-rate-spread shape — confirmed structurally distinct in the original transformer-validation pass.
- **Expected visual difference:** confirmed in Phase 4/prior mission — visually and structurally unlike the banking pilot's frames, inspected directly, not assumed.

### 6. `se_index_fund_tracking`

- **Why selected:** the only exemplar with zero computed-arithmetic payoff (proving System Explanation doesn't require a "$X × Y% = Z" beat to qualify), broad investing-audience relevance, and — like exemplar 5 — already has a design-time claim-control classification from the transformer-validation mission ready to promote. Selected specifically to pair with exemplar 5 on low mutual similarity: payment infrastructure vs. fund-tracking mechanics are unrelated domains and unrelated proof shapes (linear chain vs. compositional-replication-with-feedback-loop).
- **Module map:** `render_hook_reveal_clip` for every scene + `render_brand_close_clip` — same zero-new-code profile as exemplar 5.
- **Scene plan:** hook (`THE FUND DOESN'T PREDICT` → `IT COPIES`) → mechanism (index provider sets the list → fund buys the same companies → weighted by size) → payoff (index changes its list → fund rebalances to match) → qualification (small tracking error is normal / past tracking does not guarantee future results) → brand_close.
- **Expected proof difference:** a feedback loop (index changes → fund reacts) rather than a one-directional flow — the most structurally distinct mechanism shape of all six exemplars.
- **Expected visual difference:** confirmed in the prior transformer-validation mission's manual frame inspection — distinct from both the banking pilot and `se_credit_card_payment_flow`.

## Mutual-similarity check across all six

None of the six exemplars appear as a `similarity_risk` pair with each other in the topic universe (checked directly against `finance_topic_universe.json`) — the shortlist is internally low-similarity by the same measure Phase 5 validated against real output, not just by title.

## What promotion to "live pilot" actually requires next (not done in this pass)

Per Phase 3's coverage-mechanics finding: a real `CanonicalEvidenceContract` entry in `canonical_evidence.py`, a topic-spec dispatch entry in the relevant `finance_graphics.py` function(s), and (for the two System Explanation exemplars specifically) a `claim_control.py` dispatch entry promoting the existing design-time `claim_control_map.json` classification into the live pipeline. No renderer or compositor change is required for any of the six.
