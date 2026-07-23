# Evidence brief — se_credit_card_payment_flow

**Core question:** How does money actually move when you tap your card?

**Core claim (non-numeric, mechanism-only):** A card payment passes through several distinct intermediaries (merchant, acquiring bank, card network, issuing bank) between authorization and final settlement — it is not a single instant transfer between the cardholder and merchant.

## Computed results

None. This topic makes no illustrative arithmetic claim (unlike the Calculation family's compound-interest example) — every figure below is a range drawn from general, well-established payment-industry norms, not a computed number requiring a canonical source.

## Prohibited claims (would materially distort the mechanism)

- "the cardholder is charged the interchange fee directly" — false; interchange is a merchant-side cost.
- "payment settles instantly for the merchant" — false; authorization is near-instant, settlement is not.
- "the fee is a fixed, universal rate" — false; rate varies by network, category, and processor agreement.

## Required qualifiers

- Interchange rate varies by card network, merchant category, and processor agreement — never state a single universal number as fact.
- Settlement (funds reaching the merchant) is a separate, slower process from authorization (the approve/decline the cardholder sees) — never conflate the two.

## Why this topic (transformer-validation rationale)

Structurally distinct from the banking pilot: banking is a *pooled-funding* mechanism (many-to-many, no discrete per-transaction path); this is a *sequential actor-flow* mechanism (one transaction, five discrete hops in a fixed order). Proves the System Explanation family isn't just "the banking visual pattern with different words" — it demonstrates a genuinely different proof shape (chain-of-custody flow vs. funding-pool-plus-rate-spread).
