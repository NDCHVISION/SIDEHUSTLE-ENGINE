# Finance Exemplar Variety Report

**Method:** compared real generated storyboards (old grammar vs. new grammar, per family) and real System-Explanation exemplars against the banking pilot — structural JSON comparison plus direct visual inspection of rendered frames, not titles or descriptions.

## 1. Are the two Calculation grammars meaningfully distinct?

**Yes, at exactly the level that matters, and deliberately not more than that.**

| | Original (`calculation_equation_v1`) | New (`calculation_curve_v1`) |
|---|---|---|
| Scene sequence | hook → proof → payoff → brand_close | hook → proof → payoff → brand_close (**identical**) |
| Hook/payoff renderer | `render_hook_reveal_clip` | `render_hook_reveal_clip` (**identical**) |
| **Proof-beat renderer** | `render_counter_clip` (stacked-text equation box) | **`render_curve_threshold_clip` (a chart)** |
| Proof-beat visual composition | Bordered box, up to 3 stacked text lines | Line chart with a sweep-reveal and a threshold marker |

The scene *rhythm* (what beat comes when, how long each holds, where captions sit) is intentionally unchanged — that rhythm was already tuned and tested across every prior Calculation render, and changing it would have reintroduced exactly the kind of caption-timing risk this whole engagement has repeatedly caught and fixed. What changed is the *one* scene the viewer actually watches the proof happen in — from a static equation reveal to an animated chart. Confirmed by direct visual inspection: `compound_100mo_20yr`'s proof frame and `calc_mortgage_amortization`'s proof frame are structurally unrelated compositions (a bordered three-line box vs. a chart with axis and marker), not a reskin of each other.

## 2. Are the two Decision Comparison grammars meaningfully distinct?

**Yes, and more dramatically than Calculation's pair** — because the underlying claim shape is genuinely different, not just the rendering.

| | Original (`decision_comparison_cumulative_line_v1`) | New (`decision_comparison_condition_map_v1`) |
|---|---|---|
| Proof-beat renderer | `render_decision_comparison_clip` (two-series line chart + breakeven marker) | `render_condition_map_clip` (a list of conditions with winners) |
| What it claims | A specific numeric crossover point | A set of "wins under condition X" statements plus a "depends on" synthesis |
| Visual composition | Comparison panel + line chart | Rows of text with gold/neutral winner indicators + a bordered conclusion box |

This pair is the strongest evidence in the whole mission that "second grammar" isn't just a cosmetic reskin: `dc_15yr_vs_30yr_mortgage` (new grammar) and `dc_rent_vs_buy_breakeven` (original grammar) don't just look different, they **make a different kind of claim** — one shows a computed number, the other shows a conditional judgment. Confirmed by inspecting both `2_proof.png` frames directly.

## 3. Do System Explanation topics feel like separate mechanisms?

**Yes**, consistent with the prior transformer-validation mission's finding, now reconfirmed with these two topics promoted to live status rather than just design-time contracts:

- `se_how_banks_make_money`: pooled funding, many-to-many, a rate-spread arithmetic payoff.
- `se_credit_card_payment_flow`: a fixed-order sequential actor chain (5 named parties), no arithmetic payoff — timing/fee facts instead.
- `se_index_fund_tracking`: compositional replication with a feedback loop (index changes → fund reacts), no arithmetic payoff at all.

All three share the identical renderer (`render_hook_reveal_clip` for every beat) — the variety here is entirely in stage *content* (which actors, how many steps, what the mechanism actually is), not in the visual shell. This is the opposite distribution of variety from Calculation/Decision Comparison (where the shell itself now varies) — a genuinely different, and complementary, source of visual distinctiveness across the two family types.

## 4. At what cadence would repetition become noticeable?

Directly updates the capability audit's Phase 5 finding, which is now measurably better for Calculation and Decision Comparison:

- **Before this mission:** any two videos in the same family looked like the same video with different numbers — repetition risk after 2-3 same-family videos in a row.
- **After this mission:** a family now has *two* visual shells. A programmed rotation (alternate grammars within a family) pushes same-shell repetition out to roughly every 4-6 same-family videos instead of every 2-3 — a real, measurable improvement, not a full solve. Repetition within a single grammar (e.g., two `calculation_curve_v1` videos back to back) is still a risk at high cadence; this mission built a second option, not an unlimited supply of options.
- **System Explanation** remains the family least prone to noticeable repetition at any modeled cadence, because its variety comes from content, not shell — unchanged by this mission, still the strongest family on this specific measure.

## 5. Which grammar should be used for which topic conditions?

A concrete rule, derived directly from what actually broke or worked well across the six exemplars and the four grammar-comparison analyses:

- **Use the original equation/cumulative-line grammar when:** the topic has a real, defensible, single computed number as its payoff (a specific dollar figure, a specific breakeven year) — the original grammars exist specifically to show that number clearly, and showing it is the strongest possible proof.
- **Use the new curve/condition-map grammar when:** the topic's real answer is a *process over time* (curve) or a *set of conditions* (condition map) rather than one clean number — forcing such a topic into the original grammar produces exactly the strain this mission found in the audit (`dc_fixed_vs_variable_rate` captioning itself "NO GUARANTEED WINNER" inside a chart built to show a guaranteed-looking crossover).
- **Never use the condition-map grammar to avoid computing a real number that does exist** — if a topic genuinely has a clean, defensible crossover (like `dc_rent_vs_buy_breakeven`), the numeric grammar remains the stronger proof and should stay the default; the condition map exists for topics where a number would be dishonest, not as a way to dodge showing one that's actually available.
