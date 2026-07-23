# Transformer validation report — se_credit_card_payment_flow

## Storyboard result

Generated via `scripts/run_transformer_storyboard.py docs/v2/transformer_validation/se_credit_card_payment_flow/topic_contract.yaml` — real output, see `storyboard_report.json`/`.md` and `storyboard/*.png` in this directory.

- **5/5 scenes rendered** (hook, mechanism, payoff, qualification, brand_close).
- **9.91s execution time** (target < 120s, hard ceiling 120s) — well within target.
- **$0.00 provider cost.**
- **Renderer functions used:** `render_hook_reveal_clip`, `render_brand_close_clip` — the exact same two functions the banking pilot uses. Zero new renderer functions, zero new compositor branches.
- Manually inspected `storyboard/2_mechanism.png`: correct 4-stage actor-flow text, correct Finance visual identity (dark background, bone-white body text, telemetry-gold final-stage accent), no rendering defects.

## Success-criteria check (against the mission's 10-point list)

1. **Compiles without new renderer architecture** — pass. No change to `finance_graphics.py` or `compositor.py` was needed for this topic.
2. **No topic-specific compositor branch added** — pass. `compositor.py` was not touched.
3. **Existing modules reused** — pass. See `visual_module_map.json` — every module maps to an existing renderer function.
4. **Storyboard visually distinct** — pass. Actor-flow mechanism scene (four sequential named parties) is visually and structurally unlike banking's funding-pool scene.
5. **Storyboard accurately represents its mechanism** — pass, by construction: stage text was written directly from the evidence brief's mechanism description, not adapted from another topic's frames.
6. **Claim-control levels assigned** — pass. See `claim_control_map.json` — 6 FREE fields, 3 LOCKED fields (settlement timing, fee statement, qualification), 0 CONSTRAINED (reserved level not needed here).
7. **No unsupported claims** — pass. Every LOCKED field's text is a general, well-established payment-industry fact (multi-party settlement chain, merchant-side interchange fee, rate variability), not a number requiring a canonical computed source.
8. **Preview timing target met or documented** — storyboard met its target (9.91s « 120s). Lightweight motion preview was not generated for this specific topic in this pass (see Scope note below); the underlying fast-preview infrastructure itself is validated separately against the banking topic in `docs/v2/performance/FAST_PREVIEW_PROFILE.md`.
9. **Structural variety demonstrated** — pass. See Structural comparison below.
10. **Banking topic not reused as the visual pattern for every new topic** — pass. Mechanism scene uses a linear actor-chain (5 named parties, fixed order) rather than banking's pooled-funding-plus-rate-spread shape.

## Structural comparison to the banking pilot

| | Banking pilot | This topic |
|---|---|---|
| Mechanism shape | Many-to-many pooled funding | One-to-one sequential actor chain |
| Payoff content | Computed arithmetic ($ amounts from a canonical source) | Timing + rate-range facts, no computed number |
| Qualification content | Gross vs. net (costs/losses reduce the spread) | Rate variability + settlement-vs-authorization distinction |
| Actors | Depositors, borrowers, "the bank" (abstracted) | 4 explicitly named intermediaries |

## Scope note (No Final Video Rule)

Per the mission's explicit instruction, this topic produced only the required design/documentation artifacts and a real, zero-cost storyboard — no script generation, no voice synthesis, no full render, no premium-provider API calls. `claim_control_map.json` is a design-time classification, not yet wired into `youtube/v2/claim_control.py`'s live dispatch table; that wiring (a data-only addition) is the natural next step before any real render of this topic is attempted, and is explicitly out of scope for this pass.

## Classification

**Storyboard-validated, transformer-compatible.** No blockers to eventually promoting this from a design-time contract to a live pipeline topic.
