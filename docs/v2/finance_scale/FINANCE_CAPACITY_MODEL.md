# Finance Capacity Model

**Method:** every number below is computed from real data gathered in Phases 1-6 (the topic universe, the coverage analysis, real render/preview/storyboard timings from this and prior missions) — not estimated in the abstract.

## The single most important number in this document

**Only 3 topics are actually renderable today** (`compound_100mo_20yr`, `dc_rent_vs_buy_breakeven`, `se_how_banks_make_money` — the only topics with a real, live-wired `CanonicalEvidenceContract` and topic-spec dispatch entry). The other 92 "expressible" topics from Phase 3 still need a real evidence contract written and reviewed before they can render — genuine editorial/research work, not a mechanical step. **Every cadence model below is a model of what becomes possible if that work is done, not a claim that it's done.**

## Topic runway at each cadence, current state

| Cadence | Videos/week | Videos/month | Videos/year | Runway on the 3 live-wired topics | Runway on all 92 expressible topics (if every one gets an evidence contract written) |
|---|---|---|---|---|---|
| 1/day | 7 | ~30 | 365 | **3 days** | 92 days (~3.1 months) |
| 2/day | 14 | ~60 | 730 | **1.5 days** | 46 days (~1.5 months) |
| 3/day | 21 | ~90 | 1,095 | **1 day** | 31 days (~1 month) |

**Read this soberly.** Even in the best case — every one of the 92 "expressible" topics gets a real evidence contract written, at any cadence — the current topic universe runs out inside a single quarter. A full year at 1/day requires roughly 4x today's topic universe (~400+ topics); 3/day requires roughly 12x (~1,200+). This is the actual, unresolved gate on "3 per day," not compute cost or render time (both of which are cheap — see below).

## Proof-family distribution at scale

Per Phase 2/3, the 102-topic universe splits System Explanation 47 / Calculation 24 / Decision Comparison 23 (plus 8 requiring a family that doesn't exist yet). If topic selection is proportional to this split, roughly **46% of any cadence's output would be System Explanation** — consistent with Phase 5's finding that System Explanation is currently the most visually varied family, which is fortunate (it's also the family that would appear most often) but should not be treated as guaranteed to stay true as the topic universe grows.

## Visual repetition risk at scale

Directly from Phase 5: within Calculation or Decision Comparison, every video shares one visual shell. At 1/day with proportional family selection, a Calculation video appears roughly every 4 days and a Decision Comparison video roughly every 4-5 days — likely tolerable. At 3/day, a Calculation video could appear multiple times per week, and without deliberate spacing, could appear on **consecutive days** — this is where Phase 5's "repetition becomes noticeable within 2-3 videos of the same family" finding becomes a real production risk, not a theoretical one. **This is the strongest evidence-based argument for not going straight to 3/day**, independent of topic-runway or review-burden constraints.

## Asset reuse risk

`youtube/v2/storage.py`'s `AssetRecord` (`use_count`, `cooldown_until`, `cooldown_history`) and `topics.py`'s `check_hook_cooldown` (14-day default) provide real, tested cooldown infrastructure. At 1/day, a 14-day hook cooldown across a ~90-strong eventual topic pool is comfortable. At 3/day, the same 14-day window covers 42 videos — meaning the hook-cooldown pool needs to be at least that large to avoid forcing a cooldown violation, which is smaller than the 92-topic universe but assumes every topic contributes a genuinely distinct hook, not yet verified at that scale.

## Evidence-review burden

Writing and reviewing one real `CanonicalEvidenceContract` (computed_results, exact_claims, prohibited_claims, required_qualifiers) is editorial/research work with no existing time measurement in this codebase — this audit does not fabricate one. What is known: the 3 existing contracts (banking, rent-vs-buy, compound-growth) each went through multiple real correction rounds during their original validation missions before being considered reliable, and 36/102 topics (35%) in the universe carry `factual_risk: high`, meaning a materially larger fraction of the backlog needs the more careful, LOCKED-claim-control treatment (per `docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md`), not just a quick contract.

## Preview and render cost/time — genuinely cheap at any modeled cadence

| Stage | Per-video cost | Per-video time | At 1/day | At 3/day |
|---|---|---|---|---|
| Storyboard | $0 | ~8-9s | ~9s/day | ~27s/day |
| Fast preview | $0 | ~318.5s (5.3 min) | ~5.3 min/day | ~16 min/day |
| Final render | ~$0.06-0.08 (banking pilot: $0.0755) | ~760s (12.7 min) | ~$0.08/day, ~13 min/day | ~$0.23/day, ~38 min/day |

**Compute and provider cost are not the constraint at any cadence modeled here** — even 3/day costs under $0.25/day in provider fees and well under an hour of render compute. The real constraints are topic runway (above) and human-review burden (below).

## Human-review burden — the other real bottleneck

Every real render across this engagement's history (banking: 3 rounds; rent-vs-buy: 2 rounds; compound-growth: several rounds during the master-template lock pass) needed genuine human/manual frame-by-frame review to catch defects automated checks missed — this is this whole project's own established, repeatedly-reinforced practice, not a hypothetical. At 1/day, that's one real manual review per day, indefinitely. At 3/day, three. This scales linearly and does not get cheaper with volume — it is the most likely practical ceiling on cadence, more binding than compute cost.

## Rejection rate — honestly unmeasured, not fabricated

The Quality Gate has 38 real automated checks (Phase 1), but this engagement has only produced a handful of real full renders total, all eventually passing after correction — there is no statistically meaningful rejection-rate percentage to report. **Stating a specific rejection-rate number here would be fabricating precision this project doesn't have yet.** What can be said: every real render to date needed at least one correction round before being considered publishable, suggesting a first-pass rejection rate closer to "most of the time" than "rarely" for genuinely new topics — expect this to improve as more topics accumulate real evidence-contract and claim-control precedent to reuse, per Phase 6's ranking.

## Minimum required inventory per cadence (honest recommendation)

| Cadence | Minimum topic inventory (with real evidence contracts, not just "expressible") | Minimum module inventory | Cooldown notes |
|---|---|---|---|
| 1/day | ~90-100 topics with real contracts, refreshed quarterly | Current 3-family set is sufficient; Ranking B's second-shell modules (Phase 6) strongly recommended before sustained 1/day | 14-day hook cooldown comfortable |
| 2/day | ~180-200 topics | Ranking B's second shells become close to required, not just recommended, to avoid same-family back-to-back repeats | 14-day cooldown requires a larger pool; consider extending |
| 3/day (controlled) | ~270-300 topics, OR accept periodic topic reuse with materially longer cooldowns | Ranking B required; at least one Ranking A module (`cash_flow_path`) recommended for topic-runway relief | 14-day cooldown very tight at this volume; needs real measurement, not assumption |

## Explicit refusal rule

**A cadence slot stays empty rather than publish a video that does not clear its thresholds.** Concretely, for any scheduled slot:

1. If no topic in the current inventory has a real `CanonicalEvidenceContract` passing evidence-alignment checks, the slot is skipped.
2. If the only available topics would violate the hook/asset cooldown window, the slot is skipped rather than force a repeat.
3. If the Quality Gate's 38 checks do not all pass (or, for a claim-controlled topic, if locked-block integrity fails), the slot is skipped — this is already how `live_run.py` behaves (exits non-zero on a reject-severity Quality Gate failure), not a new rule this audit is proposing.
4. If a human reviewer has not signed off, the slot is skipped — the manual-review step is not optional at any cadence modeled here, per the human-review-burden section above.

This rule is not new — it already exists in the pipeline (`live_run.py`'s exit-non-zero behavior, the Quality Gate's reject-severity checks). This document's contribution is stating explicitly that cadence targets in this report are *ceilings*, not *quotas* — 3/day is a maximum the system could technically attempt, never a minimum it must hit.
