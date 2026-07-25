# Decision Comparison — Second Scene Grammar

## The problem, restated with evidence

Phase 5 of the capability audit found that every Decision Comparison topic shares one visual shell — the comparison panel + cumulative cost line + break-even marker built on `render_decision_comparison_clip`. A closer look at the 23 Decision Comparison topics in the audited universe surfaces a second, sharper problem beyond pure repetition: **several topics don't actually have a clean numeric crossover to show at all.** `dc_fixed_vs_variable_rate`'s own storyboard (generated in the capability audit) already had to caption itself "NO GUARANTEED WINNER" — the existing grammar was stretched to express a conditional answer it isn't built for.

## Candidates compared

| Criterion | Better-When Condition Map | Crossover Timeline | Weighted Decision Matrix | Criteria Heatmap | Scenario Tree |
|---|---|---|---|---|---|
| Topics unlocked (of 23) | **7+**: `dc_credit_union_vs_bank`, `dc_w2_vs_1099`, `dc_high_deductible_vs_low_deductible`, `dc_fixed_vs_variable_rate`, `dc_roth_vs_traditional`, `dc_term_vs_whole_life_mechanism`, `dc_extended_warranty_worth_it` | 0 — this **is** the existing grammar (`render_decision_comparison_clip`'s cumulative-cost-line-plus-breakeven-marker already fills this role); building it again would not be a second grammar | 5-6, similar set to Condition Map | 5-6, similar set to Condition Map | 2-3 — most DC topics are single binary choices, not multi-step branching decisions |
| Visual distinctiveness from existing grammar | High — rows/criteria, not a line chart | **None — it's the same chart** | High | High | High, but layout risk on a narrow portrait frame |
| Mission requirement: supports "depends on" conclusions | **Yes, natively** — the grammar's entire point is per-condition winners plus a synthesized conclusion | N/A (subsumed) | **No** — a weighted score computes a single winner, actively working against genuine conditionality | **No** — a static grid presents a fixed verdict per cell, not a narrative | Partially, but through branching complexity rather than a clear "depends on X" statement |
| Mission requirement: avoids "simplistic green vs. red bias" | **Yes** — reuses Bone White/Telemetry Gold, no literal red/green | N/A | Risk — a single numeric score implies false objectivity about a subjective weighting | **High risk — this is almost definitionally the pattern the mission told us to avoid** | Low risk, but for other reasons (no comparison bias, just complexity) |
| Mission requirement: supports >2 criteria | **Yes, natively** — each row is one criterion, arbitrarily many rows | N/A | Yes | Yes | Awkward — each additional criterion multiplies branches |
| Engineering effort | **Medium** — new row-based layout, reuses existing text/font/color infrastructure heavily, no new chart math | N/A | Medium-high (needs a weighting/scoring UI concept that doesn't exist) | Medium (grid layout) | High (tree layout, multiple connection points) |
| Cross-channel reuse | Plausible — "which option wins depends on condition X" generalizes to Tech (tool A vs. B depends on team size) and Luxury (lease vs. own depends on hold period) | N/A | Plausible but carries the same false-objectivity risk into those channels | Plausible but carries the same bias risk into those channels | Plausible but high complexity discourages reuse |
| Compositor compatibility | Full — same frame-sequence pattern as every other renderer | N/A | Full | Full | Full, but more frames/positions to get right |

## Selected: Better-When Condition Map

The clearest win of any grammar decision in this whole mission: it unlocks the most real topics (7+), is the *only* candidate that natively satisfies two explicit mission requirements ("depends on" conclusions, avoiding green/red bias) rather than fighting against them, and costs less to build than the two candidates that do satisfy the topic count (Weighted Matrix, Heatmap) because it needs no new scoring/color-coding concept — it needs a list of conditions and a winner per condition, both plain data. Weighted Decision Matrix and Criteria Heatmap were both rejected specifically because they push toward exactly the false-certainty/bias failure mode the mission called out by name, not merely because they cost more. Crossover Timeline was rejected because it isn't a second grammar at all — it's a description of the grammar that already exists. Scenario Tree was rejected on topic fit and layout risk for a narrow portrait frame.

## Grammar requirements (verified against implementation)

- **Serves ≥3 Finance topics:** confirmed — 7 real topics fit without forcing, more than any Ranking-A module in the capability audit's own module-gap analysis.
- **Plausibly transfers to Tech and Luxury:** see cross-channel row above.
- **Expresses conditional decisions, not fake universal winners:** the renderer's `conditions` list is exactly `[{condition, winner}, ...]` — there is no code path that collapses this into one number the way a weighted score would.
- **Shows assumptions clearly:** each condition row's text states the assumption driving that row's winner (e.g. "IF YOU STAY 10+ YEARS") — the assumption is the row label, not hidden metadata.
- **Supports more than two criteria:** the layout is a variable-length list, not a fixed 2-row/2-column structure.
- **Supports crossover or threshold logic:** a condition can itself express a threshold ("IF YOUR RATE EXCEEDS X%") — the grammar doesn't require a continuous numeric crossover, but doesn't prohibit expressing one in words either.
- **Avoids simplistic green-versus-red bias:** every winner label renders in the same Telemetry Gold used everywhere else in the Finance visual identity for "the relevant/favored option in this context" — never a literal red/green pair, and never implies the non-winning option is bad, only that it's not favored under that specific condition.
- **Allows "depends on" conclusions:** the final `conclusion` field is free text, explicitly designed to hold a synthesis like "the right choice depends on how long you plan to stay" rather than forcing a single winner.
- **Configuration, not topic-specific branches:** `render_condition_map_clip()` takes `option_a_label`, `option_b_label`, `conditions`, `conclusion` as plain data — no `topic_id` parameter, matching every other renderer.
- **Defines uncertainty/qualification behavior:** if `conclusion` is empty, no synthesis line is drawn at all rather than fabricating one — the same "never fake it" discipline as every other grammar's optional-marker behavior.

## Machine-readable grammar definition

`youtube/v2/scene_grammars/decision_comparison_condition_map_v1.py` — same pattern as the Calculation grammar's definition module.
