# Finance Module Gap Analysis

**Method:** every candidate below is counted directly against the 102-topic universe (`youtube/v2/config/finance_topic_universe.json`) and the real diversity finding from Phase 5 — not proposed speculatively. The mission's New Module Acceptance Law is applied literally: **a module is only approved if it unlocks ≥3 topics AND ≥2 channels could eventually use it AND no existing module combination already expresses the concept AND it doesn't require a new topic-specific renderer branch.**

## Two different kinds of gap, scored separately

Phase 5 found that within-family repetition is a *layout* problem (every topic in a family shares one visual shell), while the topic universe's `new_reusable_module_required` flags are a *coverage* problem (specific topics literally cannot render without new code). These need separate rankings because they're solved by different work and serve different goals.

## Ranking A — coverage-unlocking modules (new topics become renderable)

| Module | Topics unlocked | Families | Cross-channel reuse | Effort | Existing-module check | Priority |
|---|---|---|---|---|---|---|
| **`cash_flow_path`** | 3 (`own_royalty_income_flow`, `se_cash_flow_vs_profit_mechanism`, `own_depreciation_mechanism`) | system_explanation (1, already implemented) + ownership_and_wealth (2, needs the family too) | Tech, Luxury (2/3 topics) | Medium | No existing module shows a value flowing/accumulating over time as a path rather than a single point — genuinely new. | **1 (highest)** — the only candidate with an immediately-reachable topic in an already-implemented family; the other two just need the module once Ownership and Wealth gets built, not more. |
| **`behavioral_loop`** | 3 (`behav_loss_aversion_investing`, `behav_lifestyle_inflation`, `se_moral_hazard_insurance_mechanism`) | behavioral_finance (all 3 — zero existing code) | Tech, Luxury (2/3 topics) | Medium-high (behavioral content needs a distinct before/after or cyclical visual, not a linear flow) | No existing module expresses a repeating cycle/before-after choice framing. | **2** — clears the acceptance law, but all 3 topics also require standing up the whole Behavioral Finance family first, so the real cost is higher than the module alone. |
| Combined `equation_reveal` + `comparison_panel` pattern | 2 (`se_expense_ratio_drag_mechanism`, `calc_tax_advantaged_growth_delta`) | calculation (both, already implemented) | — | Low (composition of two existing renderers, not a new one) | **Rejected as a "new module"** — both primitives already exist; what's missing is a thin wrapper calling both in sequence, not new rendering code. | **Not a module gap** — configure existing modules, per the mission's own instruction. |
| `amortization_curve` | 1 (`se_amortization_curve_mechanism`) | system_explanation | — | Medium | Distinct from `equation_reveal` (a curve over time, not a single equation). | **Rejected under the Acceptance Law** — only 1 topic. Note: this shape is likely reusable for `own_depreciation_mechanism`'s depreciation curve too (flagged in the topic universe as a "worth reusing once built" cross-reference) — if that reuse is confirmed, this would clear the 3-topic bar; not confirmed in this pass. |
| `stacked_ownership_map`, `risk_heatmap`, `scenario_branch`, `fee_layer_breakdown` | 1 each | business_ownership / risk_and_protection / risk_and_protection / financial_systems | Various | Medium-high each | Each distinct from existing modules. | **Rejected under the Acceptance Law** — 1 topic each, below the 3-topic bar. Revisit if the topic universe grows into these clusters further. |

## Ranking B — variety-improving modules (existing topics render more distinctly)

This ranking doesn't come from the topic universe's `new_reusable_module_required` flag — it comes directly from Phase 5's finding that Calculation and Decision Comparison each have exactly one visual shell, used by all 24 and 23 topics in that family respectively.

| Candidate | Topics affected | Families | Cross-channel reuse | Effort | Priority |
|---|---|---|---|---|---|
| **A second Calculation scene grammar** (e.g., a horizontal timeline/milestone reveal instead of the vertical bordered-equation box, for topics like `calc_business_breakeven_point` or `calc_emergency_fund_runway` that aren't really "growth over time" stories) | Up to 24 (every Calculation topic, though not all need it — simple single-value topics benefit most) | calculation | Likely — a milestone/timeline shape is generic enough for Tech/Luxury calculation-style content | Medium | **1** — this is the single highest-leverage variety fix identified in this entire audit: it doesn't unlock a single new topic, but it's the difference between Calculation reading as one template reused 24 times and reading as a genuinely varied family. |
| **A second Decision Comparison scene grammar** (e.g., a criteria-matrix/checklist reveal for topics like `dc_credit_union_vs_bank` or `dc_w2_vs_1099` that are structural comparisons, not cumulative-cost-over-time comparisons — the comparison-panel-plus-cost-line shape doesn't fit these well today, they were still assigned it in Phase 2/4 for lack of an alternative) | Up to 23 | decision_comparison | Likely | Medium | **2** — same category of fix, same magnitude of benefit. |

**This ranking B pair, not any single item in Ranking A, is this audit's actual top recommendation** — it affects far more topics (47 combined vs. at most 3 for any Ranking A item) and directly answers Phase 5's "where does repetition begin" finding rather than adding topics the system doesn't yet need at current production volume.

## What was explicitly rejected and why

- Any module serving only 1-2 topics (`amortization_curve`, `stacked_ownership_map`, `risk_heatmap`, `scenario_branch`, `fee_layer_breakdown`, the combined equation+comparison pattern) — below the 3-topic acceptance bar, or (for the combined pattern) not actually a new module at all.
- Building out an entire new proof family (Risk and Protection, Behavioral Finance, Ownership and Wealth) — each would unlock more topics than any single module, but that's a family-level decision (Phase 9), not a module-level one, and the mission explicitly scoped this pass to measurement/recommendation, not new architecture.
