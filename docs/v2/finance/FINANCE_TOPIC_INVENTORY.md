# NDCH Finance — Topic Inventory (Phase 3)

**Purpose:** a 60-topic candidate inventory (10 per proof family × 6 families), scored with the real Topic Engine (`youtube/v2/topics.py`'s `TopicCandidate` / `score_candidate()` / `DEFAULT_WEIGHTS["finance"]`) — not fabricated numbers. No scripts have been generated for any of these; this is candidate selection only, per the mission's explicit instruction.

**Method:** each topic below was built into a real `TopicCandidate` (with per-topic `channel_fit`, `specificity`, `curiosity`, `educational_value`, `evidence_availability`, `demonstrability`, `visual_potential`, `novelty`, `saturation_risk`, `monetization_fit`, `historical_performance`, `recent_topic_similarity`, `audience_relevance`) and scored with the unmodified `score_candidate()` function. The engine score column is the real output of that function, clamped 0–10, `finance` channel weights.

`factual_risk` and `estimated_production_effort` are qualitative judgments consistent with `FINANCE_FORMAT_COMPARISON.md`'s family-level conclusions (Calculation/Decision Comparison lowest factual risk and lowest effort; Behavioral Finance highest factual risk; System Explanation/Ownership & Wealth highest effort due to the shared graph-layout problem).

---

## 1. Calculation (locked family — topics listed for inventory completeness, not new production)

Content mode: **Calculation Reveal**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `calc_compound_100mo_20yr` | compound_interest | What does $100/mo become after 20yr? | Sees real gap between contributions and growth | Compounding formula, stated rate | Counter reveal + split | 8 | 7 | Low | Evergreen | 6/10 | High | Low (built) | **6.37** |
| `calc_mortgage_15_vs_30_total_interest` | mortgage_cost | How much more interest does a 30yr mortgage cost vs 15yr? | Concrete total-interest number | Amortization schedule | Cumulative interest counter | 8 | 4 | Low | Evergreen | 7/10 | Medium | Low | **6.66** |
| `calc_extra_payment_payoff_acceleration` | debt_payoff | What does one extra payment/yr save? | Small-habit payoff effect | Amortization w/ and w/o extra payment | Before/after payoff counter | 7 | 4 | Low | Evergreen | 6/10 | Medium | Low | **6.29** |
| `calc_tax_bracket_marginal_myth` | tax_scenarios | Does a raise push your whole income into a higher bracket? | Corrects a costly misconception | Marginal bracket math | Stacked-bracket counter | 7 | 3 | Medium (tax law drifts) | Time-sensitive | 5/10 | Low | Low | **6.33** |
| `calc_savings_rate_to_freedom` | savings_rate | How many years does 10% vs 25% savings rate save? | Exact year-count difference | Compounding + withdrawal assumption | Two parallel timelines | 8 | 4 | Low | Evergreen | 6/10 | High | Low | **5.83** |
| `calc_investment_return_dollar_cost_avg` | investment_return | Does DCA beat lump sum investing? | Real computed comparison | Historical/assumed return series | Two series compared | 7 | 5 | Low | Evergreen | 6/10 | Medium | Low | **5.42** |
| `calc_total_cost_of_ownership_car` | total_cost_of_ownership | What does a car really cost all-in? | Real number vs sticker price | Depreciation/insurance/maintenance/fuel | Cumulative cost + category breakdown | 8 | 4 | Low | Evergreen | 7/10 | High | Low | **6.40** |
| `calc_break_even_solar_panels` | break_even_math | When do solar panels pay for themselves? | Real break-even year | Install cost + savings rate | Cumulative savings to break-even | 7 | 3 | Medium (regional/incentive variance) | Time-sensitive | 5/10 | Medium | Medium | **5.36** |
| `calc_amortization_schedule_reveal` | mortgage_cost | Why do early mortgage payments barely touch principal? | Understands front-loaded interest | Amortization table | Principal-vs-interest split per year | 7 | 5 | Low | Evergreen | 6/10 | Medium | Low | **4.32** |
| `calc_retirement_number_needed` | savings_rate | What number do you need saved to retire? | Concrete target instead of a vague goal | Withdrawal-rate assumption + spending | Counter building to target | 8 | 4 | Low | Evergreen | 7/10 | High | Low | **6.06** |

**Family average: 5.90.** Strongest additional pilot candidate (beyond the already-shipped `calc_compound_100mo_20yr`): `calc_total_cost_of_ownership_car` (6.40) and `calc_mortgage_15_vs_30_total_interest` (6.66) — both fully reuse the existing counter/equation code with zero new modules. Not being produced this phase (Calculation is locked, per the mission's explicit instruction).

---

## 2. Decision Comparison (selected family — Phase 5/6)

Content mode: **Decision Comparison**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `dc_rent_vs_buy_breakeven` | housing_decision | At what year does buying beat renting? | Real break-even year, not a slogan | Two cumulative-cost calcs compared | Comparison panel + cost line + break-even marker | 9 | 3 | Low | Evergreen | 7/10 | High | Medium | **7.10** |
| `dc_pay_debt_vs_invest` | debt_vs_invest | Debt payoff or invest first? | Rate-based rule, not "it depends" | Debt-rate vs expected-return calc | Comparison panel + break-even + condition card | 8 | 3 | Low | Evergreen | 6/10 | High | Medium | **6.57** |
| `dc_roth_vs_traditional_401k` | retirement_decision | Roth or traditional 401(k)? | Tax-bracket-based rule | Two tax-scenario calcs compared | Comparison panel + condition card | 7 | 4 | Low | Evergreen | 6/10 | High | Medium | **5.50** |
| `dc_lease_vs_own_car` | vehicle_decision | Cheaper to lease or own a car? | Real cost comparison vs dealer talking point | Two cumulative-cost calcs | Comparison panel + cost line | 8 | 4 | Low | Evergreen | 6/10 | Medium | Medium | **5.49** |
| `dc_index_fund_vs_single_stock` | investment_decision | Does stock-picking beat an index fund? | Realistic expectation vs survivorship bias | Two return series compared | Comparison panel + cost line | 8 | 5 | Low | Evergreen | 6/10 | High | Medium | **5.48** |
| `dc_fixed_vs_variable_rate` | mortgage_cost | Fixed or variable rate cheaper over time? | Real cost range under rate scenarios | Two calcs under rate scenarios | Comparison panel + cost line + scenario branch | 7 | 4 | Medium (rate-path dependent) | Time-sensitive | 6/10 | Medium | Medium-High | **5.36** |
| `dc_cash_vs_financing_purchase` | vehicle_decision | Cash or financing cheaper? | Total-cost comparison vs "debt is bad" | Two cumulative-cost calcs | Comparison panel + cost line | 7 | 4 | Low | Evergreen | 6/10 | Medium | Medium | **5.10** |
| `dc_insurance_deductible_choice` | insurance_decision | High or low deductible plan cheaper for you? | Break-even claim-frequency number | Premium + expected-claims calcs | Comparison panel + break-even marker | 7 | 4 | Medium (claim-probability assumption) | Evergreen | 6/10 | Medium | Medium | **5.08** |
| `dc_salary_vs_equity_offer` | compensation_decision | When is lower salary for equity worth it? | Framework instead of "it depends" | Two payout scenarios | Comparison panel + scenario branch | 7 | 5 | Medium (assumption-heavy) | Evergreen | 5/10 | High | Medium-High | **4.46** |
| `dc_hys_vs_cd` | savings_decision | HYSA or CD better for your cash? | Real comparison vs "pick the higher rate" | Two return calcs under liquidity needs | Comparison panel + criteria matrix | 6 | 5 | Medium (current-rate dependent) | Time-sensitive | 5/10 | Low | Medium | **3.97** |

**Family average: 5.41 — highest of the five unvalidated families**, confirming `FINANCE_FORMAT_COMPARISON.md`'s ranking. **Strongest pilot topic: `dc_rent_vs_buy_breakeven` at 7.10 — the single highest score of any unvalidated-family topic in the entire 60-topic inventory.**

---

## 3. System Explanation

Content mode: **System Explainer**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `se_how_banks_make_money` | banking_system | How does a bank make money from your deposit? | Sees a money-flow most never think about | Lending-spread explanation | Money-flow diagram | 8 | 3 | Medium | Evergreen | 6/10 | Medium | High | **5.95** |
| `se_how_credit_scores_work` | credit_system | What moves your credit score, by how much? | Real weighting vs scattered tips | Cited scoring-factor weights | Flow diagram of weighted factors | 7 | 4 | Medium | Evergreen | 6/10 | Medium | High | **5.34** |
| `se_how_index_funds_operate` | investment_system | What happens inside an index fund? | Demystifies a widely-owned product | Pooled-ownership mechanics | Flow diagram, investors to basket | 7 | 4 | Medium | Evergreen | 6/10 | Medium | High | **5.26** |
| `se_how_insurance_pools_risk` | insurance_system | How does insurance turn risk into a stable system? | Understands pricing logic | Risk-pooling explanation | Flow diagram, many inputs to one pool | 7 | 3 | Medium | Evergreen | 5/10 | Medium | High | **5.13** |
| `se_how_inflation_erodes_purchasing_power` | inflation_system | How does inflation reduce what money buys? | Sees the mechanism, not just the % | Stated inflation rate + fixed basket | System-state transition diagram | 7 | 4 | Medium | Evergreen | 5/10 | Medium | High | **4.99** |
| `se_how_the_market_sets_a_stock_price` | investment_system | Who decides what a stock is worth right now? | Price discovery vs "price is arbitrary" | Order-book price-discovery explanation | Flow diagram, clearing price | 7 | 3 | Medium | Evergreen | 5/10 | Medium | High | **4.83** |
| `se_how_interest_rates_affect_borrowing` | rate_system | How does a policy rate change reach your loan rate? | Connects headline news to felt effect | Transmission-chain explanation, cited rates | Flow diagram, policy to bank to loan | 7 | 4 | Medium-High (current-rate dependent) | Time-sensitive | 5/10 | Medium | High | **4.33** |
| `se_how_student_loan_interest_capitalizes` | debt_system | How does unpaid interest become more principal? | Understands a quietly-growing balance | Capitalization mechanism, cited terms | Flow diagram, interest folding into principal | 6 | 4 | High (loan-term specific) | Time-sensitive | 5/10 | Low | High | **4.32** |
| `se_how_taxes_flow_through_a_business` | business_tax_system | How does revenue become your personal tax bill? | Understands owner taxation as a system | Entity-dependent conceptual flow | Flow diagram, revenue to entity to income | 6 | 4 | High (jurisdiction/entity specific) | Evergreen | 5/10 | Low | High | **3.68** |
| `se_how_equity_ownership_works` | ownership_system | What do you actually own with one share? | Corrects a surface misunderstanding | Shareholder-claim explanation | Flow diagram, company to shareholders | 7 | 5 | Medium | Evergreen | 6/10 | Medium | High | **3.24** |

**Family average: 4.71.** Confirms `FINANCE_FORMAT_COMPARISON.md`'s conclusion: strong topic runway, but every topic here needs the not-yet-built flow-node/process-arrow/input-output-block modules (arbitrary layout problem), so effort is uniformly High. Strongest topic: `se_how_banks_make_money` (5.95) — but still below Decision Comparison's median.

---

## 4. Risk and Protection

Content mode: **Risk Map**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `rp_sequence_of_returns_risk` | retirement_decision | Why do two retirees with the same average return end up differently? | A risk retirement advice rarely explains | Two return-order sequences, identical average | Risk heatmap + two cost lines compared | 7 | 3 | Low (fully computable) | Evergreen | 5/10 | High | Medium | **6.03** |
| `rp_leverage_amplifies_both_directions` | leverage_risk | How does leverage amplify gains and losses? | Understands the two-way cut before using it | Leveraged vs unleveraged computed example | Exposure map + risk heatmap | 7 | 3 | Low | Evergreen | 5/10 | Medium | Medium | **5.17** |
| `rp_common_fraud_failure_chains` | fraud_risk | What's the exact chain of steps a common scam follows? | Recognizes the pattern before it happens | Documented fraud pattern, no real victims named | Failure chain diagram | 7 | 4 | Medium (must stay generic) | Evergreen | 4/10 | Medium | Medium-High | **4.71** |
| `rp_variable_rate_debt_exposure` | mortgage_cost | How exposed are you if your rate jumps? | Real worst-case number vs vague warnings | Payment change under rate-increase scenario | Risk heatmap + downside boundary | 7 | 4 | Medium (rate-path dependent) | Time-sensitive | 5/10 | Medium | Medium-High | **4.71** |
| `rp_diversification_concentration_risk` | diversification | How much does one-stock concentration raise risk? | Real risk-reduction math | Concentration diagram, illustrative variance | Concentration diagram + risk heatmap | 7 | 4 | Medium | Evergreen | 5/10 | Medium | Medium-High | **4.67** |
| `rp_insurance_protection_layers` | insurance_system | What does each layer of insurance protect against? | Clear coverage map vs confusing policy jargon | Layered-protection explanation | Protection-layer stack | 7 | 4 | Medium | Evergreen | 6/10 | Medium | Medium-High | **4.59** |
| `rp_identity_theft_exposure_map` | fraud_risk | Where does identity theft enter, and where is it stopped? | Concrete entry/stop map vs general fear | Documented entry-point pattern | Exposure map + protection stack | 7 | 4 | Medium | Evergreen | 4/10 | Medium | Medium-High | **4.48** |
| `rp_emergency_fund_exposure` | emergency_fund | How much risk disappears with 3 months saved? | Exact risk-reduction vs "save more" | Exposure map + cushion-length number | Exposure map + protection stack | 7 | 4 | Low | Evergreen | 5/10 | Medium | Medium | **4.87** |
| `rp_liquidity_risk_locked_assets` | liquidity_risk | What if you need cash locked in an asset? | Understands liquidity risk before an emergency | Illustrative exposure explanation | Exposure map + downside boundary | 6 | 5 | Medium | Evergreen | 5/10 | Low | Medium-High | **3.56** |
| `rp_concentrated_investment_risk` | investment_decision | How much does one bad year cost a concentrated portfolio? | Real downside vs "don't put all eggs in one basket" | Illustrative loss scenario | Risk heatmap + downside boundary | 6 | 6 | Medium (overlaps rp_diversification) | Evergreen | 5/10 | Low | Medium-High | **2.48** |

**Family average: 4.53.** Needs a new color-scale system (heatmap) not required by any other family — moderate effort, moderate factual risk overall. Strongest topic: `rp_sequence_of_returns_risk` (6.03) — notably, it's fully computable (comparable rigor to Calculation/Decision Comparison), which is why it scores well above the family average.

---

## 5. Behavioral Finance

Content mode: **Behavior Check**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `bf_lifestyle_inflation_after_raises` | spending_behavior | Why does spending rise as fast as income after a raise? | Recognizes a pattern before it repeats | Cited lifestyle-inflation research | Before/after framing + behavioral loop | 7 | 4 | Medium-High (citation-dependent) | Evergreen | 6/10 | High | Medium-High | **5.45** |
| `bf_impulse_spending_triggers` | spending_behavior | What triggers an impulse purchase? | Recognizes their own trigger in the moment | Cited cue-response research | Emotional trigger map + behavioral loop | 7 | 4 | Medium-High | Evergreen | 6/10 | Medium | Medium-High | **4.73** |
| `bf_overconfidence_in_stock_picking` | behavioral_bias | Why are confident stock-pickers often wrong? | Calibrates confidence against real base rates | Overconfidence research + base-rate stat | Scenario comparison + behavioral loop | 6 | 4 | Medium-High | Evergreen | 5/10 | Medium | Medium-High | **4.71** |
| `bf_status_consumption_treadmill` | spending_behavior | Why doesn't the status item ever feel like enough? | Recognizes the treadmill vs the next purchase | Hedonic-adaptation research | Behavioral loop + before/after framing | 7 | 4 | Medium-High | Evergreen | 5/10 | High | Medium-High | **4.50** |
| `bf_recency_bias_chasing_returns` | behavioral_bias | Why do investors buy whatever just went up? | Recognizes their own timing pattern | Recency-bias / performance-chasing research | Decision tree, recent perf. overweighted | 6 | 4 | Medium-High | Evergreen | 5/10 | Medium | Medium-High | **4.58** |
| `bf_anchoring_first_price_seen` | behavioral_bias | Why does the first price seen change what you'll pay? | Recognizes anchoring next time they shop | Anchoring-effect research | Before/after framing + scenario comparison | 7 | 4 | Medium-High | Evergreen | 6/10 | High | Medium-High | **4.58** |
| `bf_mental_accounting_windfalls` | behavioral_bias | Why is a tax refund spent differently than paycheck money? | Recognizes treating identical dollars differently | Mental-accounting research | Hidden-cost sequence + behavioral loop | 6 | 4 | Medium-High | Evergreen | 5/10 | Medium | Medium-High | **4.34** |
| `bf_sunk_cost_fallacy_bad_investments` | behavioral_bias | Why is it hard to sell a losing investment? | Names a bias they've felt but couldn't articulate | Sunk-cost fallacy research | Decision tree, past-cost weighted vs ignored | 6 | 5 | Medium-High | Evergreen | 5/10 | Medium | Medium-High | **4.32** |
| `bf_loss_aversion_selling_winners` | behavioral_bias | Why do investors sell winners early, hold losers long? | Recognizes a bias in their own past decisions | Loss-aversion / disposition-effect research | Behavioral loop | 6 | 5 | Medium-High | Evergreen | 4/10 | Medium | Medium-High | **4.40** |
| `bf_risk_tolerance_self_deception` | behavioral_bias | Why doesn't stated risk tolerance match crash behavior? | Honest self-recognition before it matters | Risk-tolerance / crash-behavior research | Before/after choice framing | 6 | 5 | Medium-High | Evergreen | 4/10 | Low | Medium-High | **3.51** |

**Family average: 4.51 — lowest of the five**, confirming `FINANCE_FORMAT_COMPARISON.md`: every topic here carries Medium-High factual risk because none reduce to `check_calculation()` and the pipeline has no citation-quality infrastructure yet. Revisit after a citation/source-quality layer exists.

---

## 6. Ownership and Wealth

Content mode: **Ownership Breakdown**

| Topic ID | Cluster | Core Question | Viewer Benefit | Evidence Required | Proof Mechanism | Visual Pot. | Sat. Risk | Factual Risk | Evergreen? | Monetization | Cross-Channel | Effort | **Engine Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `ow_cash_flow_vs_net_worth` | cash_flow | Why can a high-net-worth person still run out of cash? | Understands cash flow ≠ net worth | Cash-flow map, illustrative example | Cash-flow map | 7 | 4 | Medium | Evergreen | 6/10 | Medium | High | **4.61** |
| `ow_business_ownership_equity_stakes` | business_ownership | What does owning % of a business entitle you to? | Understands equity before evaluating a real offer | Equity-distribution explanation | Ownership tree, equity diagram | 7 | 4 | Medium | Evergreen | 6/10 | Medium | High | **4.59** |
| `ow_control_vs_access_ownership` | ownership_income | What's the difference between owning and having access? | Clarifies a subscription-era distinction | Control-vs-access comparison | Control-vs-access comparison | 7 | 5 | Medium | Evergreen | 5/10 | Medium | High | **4.05** |
| `ow_equity_ownership_vs_labor_income` | ownership_income | How is owning-income different from working-income? | Core distinction behind wealth-building advice | Capital-vs-labor-income explanation | Ownership tree + control-vs-access comparison | 7 | 5 | Medium (overlaps se_how_equity_ownership_works) | Evergreen | 6/10 | Medium | High | **3.69** |
| `ow_capital_allocation_reinvestment` | capital_allocation | Why does what you do with profit matter more than the amount? | Reinvestment as the real wealth driver | Capital-allocation explanation, illustrative | Value-chain diagram + compounding line | 6 | 5 | Medium | Evergreen | 5/10 | Medium | High | **3.62** |
| `ow_asset_accumulation_over_decades` | asset_accumulation | How does small repeated accumulation compound into wealth? | Real long-run shape of steady buying behavior | Computed accumulation series | Capital compounding line | 7 | 5 | Medium (overlaps Calculation family) | Evergreen | 6/10 | Medium | High | **3.51** |
| `ow_real_estate_leverage_and_equity` | real_estate | How does a mortgage build equity faster than cash savings? | Leveraged equity growth in a familiar asset | Equity-growth comparison | Ownership tree + compounding line | 7 | 6 | Medium (overlaps dc_rent_vs_buy) | Evergreen | 6/10 | Medium | High | **3.51** |
| `ow_dividend_vs_growth_ownership` | investment_decision | Dividend payer or growth stock — better long-run engine? | Real comparison vs one-size-fits-all preference | Two return-composition calcs | Compounding line + comparison panel | 7 | 6 | Medium (overlaps dc_index_fund_vs_single_stock) | Evergreen | 6/10 | Medium | High | **3.43** |
| `ow_intellectual_property_as_asset` | ip_asset | How does owning an idea become recurring income? | Sees IP as a concrete asset class | Royalty-flow explanation | Value-chain diagram + recurring-income flow | 6 | 5 | Medium | Evergreen | 5/10 | Low | High | **3.30** |
| `ow_royalties_as_recurring_income` | ip_asset | How does a royalty turn one work into ongoing income? | Understands royalties as a repeatable structure | Recurring-income-flow explanation | Recurring-income flow diagram | 6 | 5 | Medium | Evergreen | 5/10 | Low | High | **3.30** |

**Family average: 3.76 — lowest of the six.** Confirms `FINANCE_FORMAT_COMPARISON.md`: narrowest topic runway, most overlap with other families (several topics here are close variants of Decision Comparison or Calculation topics), and shares System Explanation's unbuilt graph-layout problem.

---

## Cross-Family Findings

**Strongest pilot topic per family:**
- Calculation: `calc_mortgage_15_vs_30_total_interest` (6.66) — not being produced, family is locked
- Decision Comparison: **`dc_rent_vs_buy_breakeven` (7.10) — highest score in the entire unvalidated-family inventory**
- System Explanation: `se_how_banks_make_money` (5.95)
- Risk & Protection: `rp_sequence_of_returns_risk` (6.03)
- Behavioral Finance: `bf_lifestyle_inflation_after_raises` (5.45)
- Ownership & Wealth: `ow_cash_flow_vs_net_worth` (4.61)

**Strongest evergreen topics** (evergreen + engine score ≥ 6.0): `calc_mortgage_15_vs_30_total_interest`, `calc_total_cost_of_ownership_car`, `calc_retirement_number_needed`, `dc_rent_vs_buy_breakeven`, `dc_pay_debt_vs_invest`, `rp_sequence_of_returns_risk`.

**Highest-risk topics** (factual risk High): `se_how_taxes_flow_through_a_business`, `se_how_student_loan_interest_capitalizes` — both entity/jurisdiction-specific, both flagged as needing explicit assumption statements or deferral until a citation-quality layer exists.

**Topics requiring current data** (time-sensitive): `calc_tax_bracket_marginal_myth`, `calc_break_even_solar_panels`, `dc_fixed_vs_variable_rate`, `dc_hys_vs_cd`, `se_how_interest_rates_affect_borrowing`, `se_how_student_loan_interest_capitalizes`, `rp_variable_rate_debt_exposure` — all need a rate/policy refresh check before script generation, not a one-time write.

**Topics appropriate for automation** (well-defined numeric inputs, low assumption ambiguity): every Calculation topic, plus `dc_rent_vs_buy_breakeven`, `dc_pay_debt_vs_invest`, `dc_roth_vs_traditional_401k`, `rp_sequence_of_returns_risk` — all reduce to `check_calculation()`-style claimed-vs-computed validation.

**Topics requiring human research** (citation-quality sourcing not yet in the pipeline): every Behavioral Finance topic, plus `se_how_taxes_flow_through_a_business`, `se_how_student_loan_interest_capitalizes`, `rp_common_fraud_failure_chains`.

**Selected pilot for Phase 5/6: `dc_rent_vs_buy_breakeven`** — highest engine score of any unvalidated-family topic, Low factual risk, High cross-channel portability, and directly demonstrates the new Decision Comparison modules (comparison panel, cumulative cost line, break-even marker) on real numbers. Full rationale in `NEXT_PILOT_RECOMMENDATION.md`.
