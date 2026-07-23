# Transformer validation report — se_insurance_risk_pooling

## Storyboard result

Generated via `scripts/run_transformer_storyboard.py docs/v2/transformer_validation/se_insurance_risk_pooling/topic_contract.yaml` — real output, see `storyboard_report.json`/`.md` and `storyboard/*.png` in this directory.

- **5/5 scenes rendered** (hook, mechanism, payoff, qualification, brand_close).
- **11.33s execution time** (target < 120s) — well within target.
- **$0.00 provider cost.**
- **Renderer functions used:** `render_hook_reveal_clip`, `render_brand_close_clip`. Zero new renderer functions, zero new compositor branches.

## Success-criteria check

1. **Compiles without new renderer architecture** — pass.
2. **No topic-specific compositor branch added** — pass.
3. **Existing modules reused** — pass; see `visual_module_map.json`.
4. **Storyboard visually distinct** — pass. Pooling mechanism scene is visually similar in *shape* to banking's funding-pool scene (this was deliberate — see below) but the stage text, actor set, and qualification content differ throughout.
5. **Storyboard accurately represents its mechanism** — pass, by construction from the evidence brief.
6. **Claim-control levels assigned** — pass. See `claim_control_map.json` — 6 FREE, 2 LOCKED (no-guaranteed-payout statement, exclusions/pricing qualification), 0 CONSTRAINED.
7. **No unsupported claims** — pass.
8. **Preview timing target met or documented** — storyboard met target (11.33s « 120s); lightweight motion preview not generated for this specific topic in this pass (see Scope note).
9. **Structural variety demonstrated** — pass, with one deliberate exception noted below.
10. **Banking topic not reused as the visual pattern for every new topic** — pass overall across the three-topic set, with one important caveat this topic exists specifically to test.

## Deliberate stress-test: the "closest to banking" case

This topic was chosen in part *because* it's the one most conceptually adjacent to banking (both are pooling mechanisms). It exists to answer the harder version of criterion 10: not "did we avoid reusing banking's pattern," but "even when a new topic's real-world mechanism legitimately resembles banking's, does the system still require new code, or does it silently fall back to banking's actual scene content?" Answer: it required only a new topic contract (different actors, inverted flow direction — many pay in vs. banking's two-sided deposit/lend pool, different payoff content — claims outflow vs. arithmetic spread, different qualification — exclusions/risk-pricing vs. gross/net). No code path anywhere checks `if topic_id == "se_how_banks_make_money"` and no code path needed to check `if topic_id == "se_insurance_risk_pooling"` either.

## Scope note (No Final Video Rule)

Same as the other two transformer topics: design/documentation artifacts + a real, zero-cost storyboard only.

## Classification

**Storyboard-validated, transformer-compatible.**
