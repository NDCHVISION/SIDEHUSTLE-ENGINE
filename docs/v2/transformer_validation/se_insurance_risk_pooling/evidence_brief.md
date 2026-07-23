# Evidence brief — se_insurance_risk_pooling

**Core question:** How does insurance turn one person's disaster into something affordable?

**Core claim (non-numeric, mechanism-only):** Insurance works by pooling many policyholders' premiums into a shared fund; because only a small fraction file a claim in any given period, the pool can absorb a few large losses without any individual bearing the full cost — the individual premium is priced against assessed risk, and payout is bounded by policy terms.

## Computed results

None. No illustrative arithmetic claim — the mechanism is a pooling/distribution structure, not a computed dollar example.

## Prohibited claims (would materially distort the mechanism)

- "every claim is guaranteed to be paid in full" — false; payout is bounded by policy limits and exclusions.
- "insurance eliminates risk rather than distributing it" — false; risk is spread across the pool (and often reinsured further), not eliminated.
- "premiums are the same for everyone regardless of risk" — false; pricing reflects individually assessed risk.

## Required qualifiers

- Payout is subject to policy terms, coverage limits, and exclusions — never imply unconditional, unlimited coverage.
- Premium pricing reflects individual assessed risk, not a flat community rate.

## Why this topic (transformer-validation rationale)

A fourth structurally distinct mechanism (with banking, credit-card flow, and index-fund tracking): this is *risk distribution across a pool with a claims-outflow structure*, closer in shape to banking's "pooled funding" than to the other two, but the direction of flow is inverted (many pay in, few draw out, vs. banking's many-deposit/many-lend two-sided pool) and the qualification content (exclusions, risk-based pricing) is a different category of caveat than banking's gross-vs-net distinction. Chosen specifically because it is the topic in this set closest in shape to banking, to stress-test that "closest to banking" still doesn't require copying banking's actual scene content — see Structural comparison in `validation_report.md`.
