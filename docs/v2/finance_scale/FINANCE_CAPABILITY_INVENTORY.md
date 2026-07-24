# Finance Proof Engine — Capability Inventory

**Method:** every claim below is verified against merged `main` (post-PR-#6) code, tests, and real generated artifacts — not against documentation prose alone. Where documentation and code disagree, that disagreement is reported as a finding, not silently resolved in documentation's favor.

## Proof families — maturity, verified

| Family | Code status (own config) | Real topics wired | Tests | Real artifacts | Maturity (this audit) |
|---|---|---|---|---|---|
| **Calculation** | `ImplementationStatus.LOCKED` (`finance_proof_architecture.py`) | `compound_100mo_20yr` | 103 (`test_finance_graphics.py`, shared) | `docs/v2/finance_templates/FINANCE_MASTER_TEMPLATE_V1.md` — locked template, multiple correction rounds, real renders | **PRODUCTION READY** |
| **Decision Comparison** | `ImplementationStatus.SELECTED` *(stale — see finding below)* | `dc_rent_vs_buy_breakeven` | shared with above | `docs/v2/finance/PHASE6_PILOT_VALIDATION_REPORT.md`, `PHASE7_RERENDER_VALIDATION_REPORT.md` — validated, rerendered | **FINAL-RENDER READY** |
| **System Explanation** | `ImplementationStatus.DOCUMENTED` *(stale — see finding below)* | `se_how_banks_make_money` (+3 storyboard-only via transformer validation) | 26 (`test_claim_control.py`) + evidence/graphics tests | `review_packages/system_explanation_bank_interest_v1/`, classified `SYSTEM_EXPLANATION_V1_LOCK_CANDIDATE` | **FINAL-RENDER READY** |
| **Risk and Protection** | `ImplementationStatus.DOCUMENTED` | none | none | none | **EXPERIMENTAL** (architecture documented, zero render code) |
| **Behavioral Finance** | `ImplementationStatus.DOCUMENTED` | none | none | none | **EXPERIMENTAL** |
| **Ownership and Wealth** | `ImplementationStatus.DOCUMENTED` | none | none | none | **EXPERIMENTAL** |

**Finding — the machine-readable proof-architecture config is stale.** `youtube/v2/templates/finance_proof_architecture.py` (written 2026-07-18, before the System Explanation pilot and before Decision Comparison's Phase 6/7 validation) still lists `system_explanation` as `DOCUMENTED` (architecture only, no render code) and `decision_comparison` as `SELECTED` (chosen, in progress) — both understate real, validated capability that exists today. This is exactly the "don't infer maturity from documentation alone" trap the mission warned against, caught by cross-checking against actual code, tests, and artifacts rather than trusting the file's own enum values. Recommend updating this file's status values in a future pass (not done here — out of this audit's scope, which is measurement, not engineering).

No family reaches "PREVIEW READY" as a distinct tier below Calculation's PRODUCTION READY, because fast-preview infrastructure (below) is currently topic-agnostic at the *storyboard* layer for System Explanation only — Calculation and Decision Comparison have no generic (contract-driven) storyboard/preview path yet, only their one hardcoded pilot topic each. See Phase 4 for what this means in practice.

## Scene grammars (per family, verified against `_render_scene_graphic` dispatch in `live_generation.py`)

- **Calculation:** hook (stacked reveal) → proof (sequential contributed→growth→final-balance equation counter) → payoff (escalating stacked reveal, same mechanism as proof) → brand_close. `render_counter_clip`'s `_render_equation_frame` path.
- **Decision Comparison:** hook (comparison-specific stacked reveal) → proof (side-by-side comparison panel / cumulative cost line, `render_decision_comparison_clip`) → payoff (comparison-specific escalating reveal) → brand_close.
- **System Explanation:** hook (rate/fact contrast, stacked reveal) → mechanism/proof (flow-diagram stages, stacked reveal) → payoff (arithmetic or fact stages) → qualification/explanation (designed graphic, no external footage — text-agnostic-visuals rule) → brand_close.

All three families share one underlying stacked-reveal primitive (`render_hook_reveal_clip`) for their hook/payoff/explanation beats and one `render_brand_close_clip` for brand_close — genuinely reused across families, not reimplemented per family.

## Reusable visual modules (verified against `finance_proof_architecture.py`'s own catalog + actual renderer functions)

| Module | Status | Real renderer |
|---|---|---|
| Equation Reveal | LOCKED | `render_counter_clip` / `_render_equation_frame` |
| Side-by-Side Comparison Panel | SELECTED (has code) | `_draw_comparison_panel` |
| Cumulative Cost Line | SELECTED (has code) | `_draw_cost_line_chart` |
| Break-Even Marker | SELECTED (has code) | part of `render_decision_comparison_clip` |
| Payoff Card | IMPLEMENTED | `render_hook_reveal_clip` (payoff beat usage) |
| Attention-Reset Scene | IMPLEMENTED | footage-based, `visual_director.py` |
| Brand-Close Scene | IMPLEMENTED | `render_brand_close_clip` |
| Flow Node / Process Arrow *(not in the stale catalog — added post-2026-07-18 for System Explanation)* | real code, uncatalogued | `render_hook_reveal_clip`'s stacked-stage-with-arrow rendering, used for all of System Explanation's mechanism/qualification beats |
| Criteria Matrix, Decision-Condition Card, Input-Output Block, Risk Heatmap, Protection-Layer Stack, Ownership Tree, Cash-Flow Path, Behavioral Loop, Scenario Branch | DOCUMENTED only | none — named and specced in the catalog, zero render code |

**Second finding:** the transformer-validation mission (prior pass) proved that `render_hook_reveal_clip` alone — one generic stacked-reveal primitive — can express every module the System Explanation family has needed so far (Hook Contrast, Actor Flow, Fee Path, Settlement, Many Inputs, Shared Pool, Claims Outflow, Risk Distribution, every Qualification variant) purely through configuration. The proof-architecture catalog's implied 1-module-per-concept mapping overstates how many *distinct renderer modules* actually exist versus how many are the same renderer configured differently.

## Claim-control mechanism (`youtube/v2/claim_control.py`)

Three levels: **free** (LLM-written, defense-in-depth pattern checks only), **constrained** (reserved, zero topics use it), **locked** (fixed text, assembled verbatim, structural-only validation). Only `se_how_banks_make_money` has a real dispatch entry in `structured_fields_for_topic()`. The transformer-validation topics (`se_credit_card_payment_flow`, `se_index_fund_tracking`, `se_insurance_risk_pooling`) have design-time `claim_control_map.json` classifications but are **not wired into the live dispatch table** — confirmed by `grep`, zero matches for those topic_ids in `claim_control.py`.

## Evidence-validation rules

- **`evidence.py`** — generic financial math primitives: `compound_growth`, `loan_payment`, `total_interest_paid`, `remaining_loan_balance`, `rent_vs_buy_breakeven`, `bank_lending_spread_example`, `percentage_difference`, `time_to_reach_target`, plus `scan_for_overclaims` and per-channel brief validators (`validate_finance_brief`/`validate_luxury_brief`/`validate_tech_brief`).
- **Third finding — real, verified dormant capacity:** `remaining_loan_balance`, `percentage_difference`, and `time_to_reach_target` are **never called anywhere in production code** (confirmed via `grep` across `finance_graphics.py`, `canonical_evidence.py`, `live_generation.py` — zero real call sites; `loan_payment` appears only inside a comment string, not an actual call). These are real, tested (`test_evidence.py`, 39 tests), correct computational primitives sitting unused — direct evidence that several more Calculation topics (mortgage payoff, debt payoff, breakeven-savings-target topics) require **zero new math**, only a topic-spec dispatch entry. This materially shapes Phase 3's coverage estimate.
- **`canonical_evidence.py`** — per-topic `CanonicalEvidenceContract` (computed_results, exact_claims, prohibited_claims, required_qualifiers, allowed_language). Three real dispatch entries: `dc_rent_vs_buy_breakeven`, `compound_100mo_20yr`, `se_how_banks_make_money`. `extract_prohibited_claim_hits()` and `extract_direct_transfer_claim_hits()` are topic-agnostic detectors, reused as defense-in-depth for any topic.

## Topic contract types

Two real patterns exist in production:
1. **Live-pipeline topic** (the only kind that can actually render): a `topic_id` with real dispatch entries across `finance_graphics.py`'s spec functions, `canonical_evidence.py`'s evidence contract, and (for System Explanation) optionally `claim_control.py`. Exactly 3 exist.
2. **Design-time topic contract** (`topic_contract.yaml`, this audit's own pattern from transformer validation): a self-contained YAML describing scenes/stages/evidence/claim-control classification, consumed directly by a generic storyboard script, bypassing the live-pipeline dispatch entirely. Proven for System Explanation only (3 topics). Never wired to a real render.

## Storyboard / fast-preview / final-render paths

| Path | Script | Topic-agnostic? | Real measured cost |
|---|---|---|---|
| Storyboard (System Explanation, generic) | `scripts/run_transformer_storyboard.py` | **Yes** — reads any `topic_contract.yaml` | ~10-14s, $0 |
| Storyboard (banking pilot, topic-specific) | `scripts/run_banking_storyboard.py` | No — calls `flow_diagram_*_stages_for_topic()` directly | 13.7s, $0 |
| Lightweight motion preview (generic) | `scripts/run_fast_lowres_preview.py` | Yes — takes any `topic: dict` + `script_provider`, but only exercised end-to-end against banking so far | 318.5s, $0 |
| Lightweight motion preview (banking-specific, superseded) | `scripts/run_banking_lowres_preview.py` | No | 2231.56s (superseded by the generic path above) |
| Script-only stress test | `scripts/run_banking_script_stress_test.py` | No — banking-specific | <1s, $0 |
| Final render | GH Actions `v2_live_generation.yml` → `youtube/v2/live_run.py` → `generate_live_video()` | Partially — `--topic-id` filter works for any *live-pipeline* topic (of which there are 3), not for design-time-only contracts | real ElevenLabs/Pexels cost, ~$0.05-0.08/video per prior renders |

**No storyboard-generation path exists yet for Calculation or Decision Comparison beyond their one hardcoded pilot topic each.** This is a real gap, not an oversight to gloss over — Phase 4's variety stress test can only generate *new, distinct* storyboards for System Explanation; Calculation and Decision Comparison topics beyond the two pilots would need either a new generic contract-driven script (same pattern as `run_transformer_storyboard.py`, mechanically straightforward given `render_counter_clip`/`render_decision_comparison_clip` are already generic) or reuse of the one existing pilot's script with substituted numbers — addressed directly in Phase 4.

## Quality Gate (`youtube/v2/quality_gate.py`)

38 real checks (`run_quality_gate`, `QualityGateInputs`/`QualityGateResult`), spanning: topic score, evidence sufficiency, no-overclaims, semantic relevance, novelty, duplicates, scene minimums, static-video detection, affiliate match, channel identity, audio, duration, asset validity, output-file presence, upload metadata, title quality, no-duplicate-opening, non-empty captions, hook score, real visual variance, Tech screen-recording requirement, scene fulfillment, background-asset repetition, proof-scene relationship, captions-stop-before-brand-card, no-duplicated-end-card-messaging, no-orphaned-caption-fragments, final-equation/comparison-winner/breakeven-marker/flow-chain-stage-count match canonical source, canonical-evidence-contract presence, script-evidence-alignment, cross-modal numerical consistency, required-qualifier presence, no-unsupported-claims, no-unapproved-rounding, no-conflicting-breakeven-result, text-agnostic-footage. 65 tests (`test_quality_gate.py`).

## Cooldown / similarity mechanisms (`youtube/v2/topics.py`)

Real, tested (17 tests): `check_topic_cooldown`, `check_hook_cooldown` (14-day default), `topic_text_similarity`/`similarity_to_recent` (keyword-overlap-based), `score_hook`/`rank_hooks`. `youtube/v2/storage.py`'s `AssetRecord` (`use_count`, `cooldown_until`, `cooldown_history`) provides asset-level reuse tracking, exercised in this session's own fast-preview runs.

## Asset-selection rules

`youtube/v2/visual_director.py`'s `direct_scene_visual_source()` dispatches footage vs. motion-graphic per scene purpose/topic; text-agnostic visual enforcement (heuristic + query-pool exclusions) prevents third-party-writing footage. `fetch_footage.py`'s `search_footage_with_provenance()` shuffles query order (fixed this session's earlier repetition defect) and records full provenance for cooldown tracking.
