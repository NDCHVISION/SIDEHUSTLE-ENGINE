# Calculation — Second Scene Grammar

## The problem, restated with evidence

Phase 5 of the capability audit (`docs/v2/finance_scale/FINANCE_VARIETY_REPORT.md`) found — by inspecting real rendered frames, not by inference — that every Calculation topic shares one visual shell: a bordered box with up to three stacked lines (`contributions`, `growth`, `final balance`), built entirely on `render_counter_clip`/`_render_equation_frame`. `calc_compound_growth_variant_roth`'s proof frame is pixel-layout-identical to the locked pilot's, differing only in the numbers.

## Candidates compared

Four candidates were scored against the 24 Calculation topics in the audited universe (`youtube/v2/config/finance_topic_universe.json`), not just the two required exemplars.

| Criterion | Cumulative Curve + Threshold/Payoff Marker | Threshold Crossing (narrow) | Before-and-After Balance Sheet | Input-Output Waterfall |
|---|---|---|---|---|
| Topics unlocked (of 24) | **5+**: `calc_mortgage_amortization`, `calc_debt_payoff_timeline`, `calc_emergency_fund_runway` (reframed as a depletion curve), `calc_breakeven_savings_target`, `calc_capital_gains_holding_period` | 2-3 (a strict subset of the above — every "threshold crossing" is a special case of a curve reaching a marker, but not every curve-with-a-marker topic involves an actual crossing, e.g. depletion-to-zero) | 3: `calc_variable_rate_payment_shock`, `calc_retirement_contribution_gap`, `calc_inflation_adjusted_purchasing_power` | 3: `calc_business_breakeven_point`, `calc_personal_cash_flow_gap`, `calc_buy_now_pay_later_true_cost` |
| Visual distinctiveness from existing grammar | High — a chart, not stacked text | High, but narrower | Medium — still two static panels, closer in feel to the existing box | High — but structurally closer to a bar chart than a line |
| Engineering effort | **Medium** — can reuse ~70% of `render_decision_comparison_clip`'s existing chart-drawing pattern (`_draw_cost_line_chart`'s sweep/axis/marker logic), simplified to one series | Medium — same reuse profile, narrower feature set | Low — two static frames, minimal new drawing code | **High** — multi-segment stacked layout with per-step labels has no existing analog to reuse |
| Cross-channel reuse (Tech/Luxury) | Plausible — "a value approaches a threshold over time" generalizes (Tech: uptime approaching an SLA breach; Luxury: value depreciation approaching a resale floor) | Plausible, same reasoning, narrower | Plausible but weaker — before/after framing is generic but less visually rich to reuse | Plausible — waterfalls are common in any domain with sequential cost/value steps |
| Factual clarity | High — shows the *path*, not just two endpoints, so a viewer sees *how* the number got there | High | **Lower** — shows only two static points, no mechanism visible | High — every step is visible |
| Mobile readability | Good — same portrait-chart pattern already validated in Decision Comparison | Good | Good — simple layout | Risk — multiple stacked labeled segments in a 1080-wide portrait frame need careful sizing, higher risk of caption-safe-zone collision |
| Animation complexity | Medium — sweep-reveal, same pattern as the existing chart module | Medium | Low | High |
| Compositor compatibility | Full — same `CompositeVideoClip`/frame-sequence-then-ffmpeg-encode pattern every other `render_*` function already uses | Full | Full | Full, but more frames to get right |
| Test burden | Medium | Medium | Low | High |

## Selected: Cumulative Curve + Threshold/Payoff Marker

The mission's own default preference is confirmed as the highest-leverage choice by this comparison, not merely accepted — it unlocks more real audited topics than any alternative (5+ vs. 2-3), sits at medium (not high) engineering/test cost by reusing the existing chart-drawing pattern from Decision Comparison, and is the only candidate that shows the *path* to a number rather than just its endpoints, which is a genuine factual-clarity improvement, not just a variety one. Threshold Crossing is subsumed as one marker type within this broader grammar rather than built separately. Before-and-After was rejected for weaker factual clarity (no visible mechanism). Input-Output Waterfall was rejected for this pass on engineering/test cost and mobile-readability risk — it remains a reasonable *future* candidate once the topic universe has enough waterfall-shaped topics to justify the higher build cost (per the module-gap-analysis acceptance law from the capability audit).

## Grammar requirements (verified against implementation)

- **Serves ≥3 Finance topics:** confirmed — 5 real topics in the current universe fit without forcing.
- **Plausibly serves Tech/Luxury later:** see cross-channel row above — no Tech/Luxury work performed in this pass.
- **Uses existing compositor primitives:** the new function follows the exact same frame-sequence → `ffmpeg -framerate` → encode pattern as every other `render_*` function in `finance_graphics.py`, and integrates into `youtube/v2/compositor.py`'s scene placement/caption-safe-zone system unchanged — no compositor code was modified.
- **Configuration, not topic-specific code:** the new `render_curve_threshold_clip()` function takes `label`, `values`, `time_labels`, `threshold_index`, `threshold_label`, `series_direction` as plain data — no `topic_id` parameter exists anywhere in its signature, matching the pattern already established by every existing renderer.
- **Positive and negative quantities:** the value axis auto-scales around zero exactly like `_draw_cost_line_chart` already does (`min_value`/`max_value` computed from the actual series, not assumed non-negative).
- **Time, cost, debt, savings, target progression:** validated directly against three structurally different real topics — a declining debt balance, a declining fund balance, and a declining debt balance at a different domain/scale (see validation section).
- **Caption-safe zones:** the chart is bounded to the same vertical fraction of the frame (`0.10`-`0.90` width, chart height capped) that `render_decision_comparison_clip`'s chart already uses, which was itself tuned against `captions.py`'s documented safe-zone assumption.
- **Fallback behavior:** if `threshold_index` is `None`, no marker is drawn at all — mirrors `render_decision_comparison_clip`'s existing "never fake a crossover that isn't real" rule for `breakeven_year=None`.
- **Error states:** raises `FinanceGraphicsError` on empty/mismatched-length series or non-positive duration, matching every other renderer's no-silent-failure contract.
- **Semantic labeling rules:** the series color is Bone White by default; the segment *after* the threshold marker (if any) switches to Telemetry Gold, signaling "the milestone has been reached" — reusing the existing Finance color language (gold = payoff/positive milestone) rather than inventing a new one.

## Machine-readable grammar definition

`youtube/v2/scene_grammars/calculation_curve_v1.py` — grammar metadata (applicable topics, required config fields, caption-safe-zone bounds, fallback/error rules) as an importable, introspectable module, following the same pattern as `youtube/v2/templates/finance_master_v1.py`.
