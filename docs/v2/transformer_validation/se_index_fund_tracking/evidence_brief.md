# Evidence brief — se_index_fund_tracking

**Core question:** How does an index fund actually track an index?

**Core claim (non-numeric, mechanism-only):** An index fund does not predict or select winners; it buys the same constituent companies as its target index, weighted the same way, and rebalances when the index's own list changes — its performance follows the index's by construction, not by manager skill.

## Computed results

None. This topic has no illustrative arithmetic claim — the mechanism is compositional (buy-the-list, match-the-weights), not a computed dollar example.

## Prohibited claims (would materially distort the mechanism)

- "the fund guarantees the index's return" — false; funds track, they do not guarantee.
- "the fund always matches the index exactly" — false; tracking error is normal and expected.
- "tracking error means the fund is mismanaged" — false; a small, non-zero tracking error is the expected result of fees and rebalancing timing, not a management failure.

## Required qualifiers

- Tracking error is normal and expected, driven primarily by fund fees and the timing lag of rebalancing after the index itself changes.
- Past tracking performance does not guarantee future results — the standard, required investment-content disclaimer, doubly relevant here since the whole topic is about *how closely* a fund tracks.

## Why this topic (transformer-validation rationale)

A third structurally distinct mechanism: banking is *pooled funding*, credit-card flow is *sequential actor chain*, this is *compositional replication with a feedback/correction loop* (index changes -> fund rebalances -> tracking error emerges as a byproduct). Distinct proof shape again — no computed numeric payoff at all, unlike banking's arithmetic beat, proving the family doesn't require a "$X times Y%" payoff scene to qualify as System Explanation.
