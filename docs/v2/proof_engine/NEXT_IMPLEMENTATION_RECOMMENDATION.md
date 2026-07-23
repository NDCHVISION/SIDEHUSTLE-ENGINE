# NDCH Proof Engine — Next Implementation Recommendation (Phase 4/5)

**Selected family (from `PROOF_FAMILY_COMPARISON.md`):** System Explanation, scoped to the linear-flow-chain visual grammar (`NDCH_PROOF_ENGINE_V1.md` §3).
**Selected pilot topic:** **`se_how_banks_make_money`** (Finance channel) — "How does a bank actually make money from your deposit?"
**Channel:** Finance only, per this mission's explicit prohibition on beginning Tech or Luxury implementation. The pilot exists to prove the *family* works, not to prove cross-channel reuse directly — that verification is deferred to whenever Tech or Luxury is actually authorized.

## Why this specific topic

From `NDCH_TOPIC_INVENTORY.md`, `se_how_banks_make_money` is the highest-scoring Finance/System Explanation topic (5.95), and it satisfies every criterion the mission asks the pilot to be checked against:

- **Engineering effort:** the topic's real mechanism is a clean 4-stage linear chain (deposit → lend → earn spread → spread is revenue) — no branching, no cycles, no jurisdiction-specific facts. It is the single cleanest fit for the Flow Diagram module's deliberately constrained scope of any topic in the System Explanation column.
- **Cross-channel reuse (verified, not assumed):** `NDCH_TOPIC_INVENTORY.md` shows Tech's `se_how_ai_agents_complete_a_task` (6.15) and Luxury's `se_how_scarcity_creates_luxury_value` (6.13) both score *higher* than this Finance topic and share the identical "3-5 stage cause-and-effect chain" shape — confirming the Flow Diagram module built for this pilot will transfer without new rendering work, exactly as the mission's Final Design Law requires, even though this pass only builds the Finance instance.
- **Visual distinctiveness:** genuinely different from both validated families — a stage-by-stage reveal, not a counter or a two-column comparison.
- **Educational value:** "oh, that's how it actually works" is a real, strong payoff, distinct from "what's the number" (Calculation) or "which option wins" (Decision Comparison).
- **Topic runway:** evergreen, no regulatory/tax-code dependency, no rate that goes stale (illustrative rates are explicitly framed as illustrative, matching the locked Calculation template's "assumed 7%" precedent).

## Why not a numerically "easier" topic

Several System Explanation topics scored lower specifically because they lean on jurisdiction-specific facts (`se_how_taxes_flow_through_a_business`, factual_risk: High) or require citing live rate data that goes stale (`se_how_interest_rates_affect_borrowing`, time-sensitive). Choosing one of those would satisfy "pick something easy" without genuinely proving the Flow Diagram module generalizes — the same discipline the Decision Comparison pilot selection applied when it rejected the "easiest" cash-vs-financing topic in favor of rent-vs-buy.

## Canonical facts for this pilot (illustrative, stated explicitly on-screen)

| Stage | Description |
|---|---|
| 1 | You deposit money into a savings account |
| 2 | The bank lends most of that money to borrowers (fractional reserve) |
| 3 | The bank charges borrowers a higher rate than it pays you |
| 4 | The spread between what it charges and what it pays is the bank's revenue |

Illustrative rates (stated as assumptions, not universal facts): 0.5% paid to depositors, 6% charged to borrowers, 5.5% spread. Required qualifier: "actual rates vary by bank and account type." Prohibited claims: "this applies to every bank the same way," "your money is always fully available," any absolute/guarantee framing.

## Decision

Proceeding to Phase 5: implement the Flow Diagram visual module (new), a `se_how_banks_make_money`-specific Canonical Evidence Contract, a new `flow_chain_stage_count_matches_canonical_source` Quality Gate check (alongside the existing numeric-alignment checks, which still apply to the illustrative rate figures), a System-Explanation-specific scene grammar, one real render, manual review, stop.
