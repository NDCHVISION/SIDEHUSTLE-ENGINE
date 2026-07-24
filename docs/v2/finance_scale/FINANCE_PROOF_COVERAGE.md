# Finance Proof-Family Coverage

**Method:** every one of the 102 topics in the Finance Topic Universe was classified into exactly one of the five required buckets, computed directly from the topic universe JSON's `production_effort`/`not_suitable_reason`/`topic_id` fields (see `scripts/generate_finance_topic_universe.py` for the classification logic) — not eyeballed per-topic in this document.

## Classification

| Classification | Topics | % of universe |
|---|---|---|
| **EXPRESSIBLE NOW** (already a wired, validated production topic) | 3 | 2.9% |
| **EXPRESSIBLE WITH CONFIGURATION** (existing family + existing modules, zero new code) | 82 | 80.4% |
| **EXPRESSIBLE WITH ONE REUSABLE MODULE** (existing family, one new module needed) | 7 | 6.9% |
| **REQUIRES NEW PROOF FAMILY** (Risk and Protection / Behavioral Finance / Ownership and Wealth — zero render code) | 7 | 6.9% |
| **NOT SUITABLE FOR AUTOMATION** (no honest, defensible version of the topic exists) | 3 | 2.9% |
| **Total** | 102 | 100% |

## Honest headline number

**90.2% of the topic universe (92/102 topics) is expressible today or with at most one new reusable module — zero new proof-family architecture required.** This is the real, defensible coverage claim.

It is **not** the same as "the system can produce 90% of Finance content automatically today" — see the caveats below. Coverage-of-topic-universe and readiness-for-unattended-production are different questions; Phase 7 answers the second one.

## Coverage is not inflated — three explicit exclusions

Per the mission's instruction not to force topics into unsuitable formats, three topics are excluded from every "expressible" bucket entirely, with the specific reason on record (also in `FINANCE_TOPIC_UNIVERSE.md`):

- `calc_credit_score_point_prediction` (would-be Calculation) — no public canonical formula exists.
- `fraud_identity_theft_recovery_steps` (would-be Risk and Protection) — wrong content type for the proof-shape (procedural checklist, not a system mechanism), and getting it wrong causes real user harm beyond typical factual risk.
- `crypto_market_timing_prediction` (would-be System Explanation) — no honest answer exists; would require predicting the market.

None of these were reclassified into an "easier" bucket to inflate the coverage percentage — they remain a permanent, explicit 2.9% the system should never attempt.

## Coverage by proof family

| Family | Now | Config | One module | New family | Not suitable |
|---|---|---|---|---|---|
| Calculation (24 topics assigned) | 1 | 20 | 2 | — | 1 |
| System Explanation (47 topics assigned) | 1 | 40 | 5 | — | 1 |
| Decision Comparison (23 topics assigned) | 1 | 22 | — | — | — |
| Ownership and Wealth (2 topics assigned) | — | — | — | 2 | — |
| Risk and Protection (3 topics assigned) | — | — | — | 2 | 1 |
| Behavioral Finance (3 topics assigned) | — | — | — | 3 | — |

Decision Comparison is the cleanest family in this audit: every topic assigned to it (23/23) is expressible with existing code, zero exceptions. Calculation and System Explanation each carry a small number of "one module" and "not suitable" topics but are otherwise fully covered by existing code. The three code-less families (Ownership and Wealth, Risk and Protection, Behavioral Finance) account for the entire "REQUIRES NEW PROOF FAMILY" bucket, plus one of the three "not suitable" topics happened to be conceptually adjacent to Risk and Protection.

## What "expressible with configuration" actually requires, concretely

For the 82 topics in this bucket, "configuration" means, specifically:

1. A new topic-spec dispatch entry in `finance_graphics.py` (e.g. a new `if topic_id == "..."` branch inside the relevant `*_spec_for_topic()` function) — the same mechanical pattern used to add `dc_rent_vs_buy_breakeven` alongside `compound_100mo_20yr`.
2. A new `CanonicalEvidenceContract` entry in `canonical_evidence.py`.
3. For System Explanation topics specifically, an optional (but recommended per the locked-claim-control architecture) entry in `claim_control.py`'s dispatch table for any topic with a high or medium factual-risk field.

None of this touches `compositor.py` or adds a new renderer function — it is data-layer work, the same category of change already proven safe and repeatable by the transformer-validation mission's three storyboard-only topics.

## What this coverage number does NOT claim

- It does not claim all 92 "expressible" topics have been storyboarded, previewed, or rendered — see Phase 4 for what was actually generated and inspected this pass (a representative sample, not all 92).
- It does not claim the 82 "configuration only" topics are free to add — each still needs a real evidence contract written and reviewed, which is editorial/research work, not zero-cost.
- It does not claim the system is ready for any particular production cadence — see Phase 7.
