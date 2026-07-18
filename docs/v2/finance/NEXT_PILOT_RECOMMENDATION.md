# NDCH Finance — Next Pilot Recommendation (Phase 5)

**Selected family (from Phase 1):** Decision Comparison.
**Selected pilot topic:** **`dc_rent_vs_buy_breakeven`** — "At what year does buying actually beat renting the same home?"

## The shortlist

The mission names four candidate pilots for Decision Comparison: rent vs buy, pay debt vs invest, cash vs financing, fixed vs variable interest. All four exist in `FINANCE_TOPIC_INVENTORY.md`; their real Topic-Engine scores:

| Candidate | Engine Score | Factual Risk | Current-Data Dependence |
|---|---|---|---|
| **Rent vs buy** (`dc_rent_vs_buy_breakeven`) | **7.10** | Low | Low — assumptions (rent, home price, appreciation, rate) are stated, not fetched live |
| Pay debt vs invest (`dc_pay_debt_vs_invest`) | 6.57 | Low | Low |
| Cash vs financing (`dc_cash_vs_financing_purchase`) | 5.10 | Low | Low |
| Fixed vs variable interest (`dc_fixed_vs_variable_rate`) | 5.36 | Medium | **High — result depends on where rates go, not just where they are today** |

## Evaluation against the mission's selection criteria

- **Visual clarity** — Rent vs buy has the cleanest possible two-line chart: a flat-ish rent-cost line vs a buy-cost line that starts higher (closing costs, down payment opportunity cost) and crosses below rent at a specific year. That crossing *is* the break-even marker's entire reason for existing — no other candidate on the shortlist produces as unambiguous a crossover shape. Pay-debt-vs-invest's "crossover" is a rate comparison, not a cumulative-cost crossover, so it exercises the Comparison Panel and Decision-Condition Card more than the Cumulative Cost Line or Break-Even Marker — a real pilot, but a weaker one for validating all three new modules at once.
- **Evergreen relevance** — Rent vs buy never goes stale; it doesn't depend on a specific policy, tax law, or interest-rate regime remaining unchanged (unlike fixed-vs-variable, which is only interesting *because* the current rate environment is unusual — the video's premise degrades wheneve r rates normalize).
- **Factual defensibility** — Low factual risk: the calculation is a straightforward cumulative-cost model with explicitly stated assumptions (rent, home price, down payment, appreciation rate, mortgage rate, closing costs) — the same "state the assumption, then compute honestly" discipline already proven in the locked Calculation template (stated 7% return assumption). Nothing here requires citing behavioral research or navigating jurisdiction-specific tax code, unlike several System Explanation or Ownership & Wealth topics.
- **Topic interest** — Rent vs buy is arguably the single most universally-relevant financial decision question that exists; it scores highest specificity/curiosity/audience-relevance of the whole 60-topic inventory (visual_potential 9/10, the highest in the entire inventory).
- **Cross-channel reuse** — High. Tech's "buy vs subscribe" and Luxury's "lease vs own" use the *identical* two-column/cumulative-cost/break-even shape, just relabeled — directly matching `FINANCE_FORMAT_COMPARISON.md`'s cross-channel-reuse argument for why Decision Comparison was selected as a family in the first place.
- **Ability to validate the new proof family clearly** — Rent vs buy is the only shortlist candidate that requires and exercises all three new modules simultaneously (Comparison Panel for the headline numbers, Cumulative Cost Line for the two timelines, Break-Even Marker for the crossover) in a way the viewer can visually verify against the narration. A pilot that only lightly touches one module (e.g., cash vs financing, which is closer to a single comparison-panel moment) would validate the family less convincingly.
- **Low dependence on unstable current data** — Confirmed low: unlike fixed-vs-variable (whose entire premise is "rates are unusual right now"), rent-vs-buy's assumptions (a stated rent, a stated home price, a stated appreciation rate) are illustrative inputs the video states up front, exactly like the locked Calculation template already does — no live-data dependency, no need to re-validate the video's premise as market conditions shift.

## Why not the highest-monetization or "easiest" option

Cash-vs-financing scored lowest of the four (5.10) specifically because it's the most repetitive with existing Calculation content (total-cost-of-ownership already covers similar ground) — selecting it would satisfy "pick something easy" without genuinely proving Decision Comparison expands the channel, which the mission explicitly warns against ("do not select a topic merely because it is easy... the pilot must demonstrate that the new proof family genuinely expands the channel").

## Decision

**Pilot topic: `dc_rent_vs_buy_breakeven`.**
**Assumptions to state on-screen** (mirroring the locked Calculation template's "assumed 7%" discipline): monthly rent, home purchase price, down payment, mortgage rate, home appreciation rate, closing costs, and time horizon — all clearly labeled as illustrative assumptions, not a universal claim.

Proceeding to Phase 6: implement Comparison Panel, Cumulative Cost Line, and Break-Even Marker; write a Decision-Comparison-specific scene grammar and quality-gate checks; script and render this one topic; manually review; stop.
