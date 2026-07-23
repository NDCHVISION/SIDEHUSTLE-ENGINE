# Analytics and Experimentation

Rewritten in the parity-audit pass to match `youtube/v2/experiments.py` exactly — the original version predated the hardening pass's effect-size gate and bootstrap CI, and described promotion as significance-only. See [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md).

## Capture schedule
`PerformanceSnapshot` rows ([DATA_MODEL.md](DATA_MODEL.md)) captured at 1h / 6h / 24h / 72h / 7d / 30d post-publish, each carrying its own `DataState` per metric via `MetricValue` — never a single "current" number overwriting history.

## What's captured, and what's confirmed available today
Views, shown-in-feed, viewed-vs-swiped, average view duration, average % viewed, completion, rewatch proxy, likes, shares, comments, subscribers gained, traffic source — the full mission list, now uniformly `MetricValue`-wrapped ([DATA_MODEL.md](DATA_MODEL.md)). Confirmed: only view/comment/date/duration counts were pulled from the Studio Content table in the original audit; impressions, CTR, retention curves, and demographics require the per-video Studio Analytics tab, not yet integrated — every snapshot field this isn't wired up for carries `DataState.UNAVAILABLE`, not a guess.

## Normalization (`youtube/v2/experiments.py::normalize_performance`)
Raw view counts are never compared directly across channels — the audit's own headline finding (Luxury outperforming Finance/Tech by ~60x on identical infrastructure) is exactly the trap naive comparison falls into. `normalize_performance()` computes a channel-relative z-score against the channel's own rolling history.

## Promote / continue / revise / cool down / retire — the actual current logic

```python
def decide_experiment_outcome(channel, control_scores, treatment_scores, minimum_sample,
                               prior_revise_count=0, alpha=0.05,
                               min_relative_effect=0.05, run_bootstrap=True, rng=None) -> ExperimentDecision
```

```
if sample_size < minimum_sample:
    -> "continue_testing"

test = two_sample_z_test(control, treatment)          # statistical significance
effect = compute_effect_size(control, treatment)       # PRACTICAL significance — added in the hardening pass
bootstrap = bootstrap_confidence_interval(control, treatment)  # non-parametric cross-check, attached but non-blocking

if not test.significant:
    -> "cool_down"

if not effect.meaningful:                               # relative lift magnitude < min_relative_effect (5% default)
    -> "cool_down", with an explicit "not promoting on statistical significance alone" reason

if test.treatment_is_better:
    -> "promote"
else:
    -> "retire" if prior_revise_count >= 2 else "revise"
```

**Both statistical AND practical significance are required — this is the mission's explicit "never promote based on statistical significance alone" rule as executable code, not policy.** A large enough sample making a 0.3% difference "significant" under the z-test alone no longer promotes; `compute_effect_size()`'s `relative_lift` (a business-readable `+12%`/`-8%` figure) and `cohens_d` (the standard statistical effect-size measure) are both computed, and `meaningful` gates on `relative_lift` since it's the more interpretable number for this system's actual audience.

### Bootstrap confidence interval — non-parametric cross-check
`bootstrap_confidence_interval()` (percentile bootstrap on the mean difference, 2000 resamples by default, stdlib `random` only) doesn't assume the roughly-normal sampling distribution the z-test implicitly relies on — view-count data is typically right-skewed. It's attached to every `ExperimentDecision.bootstrap` field for a human reviewer to cross-check the z-test's parametric result against, but is **not itself a blocking gate** — requiring three-way agreement (z-test + effect size + bootstrap) would be stricter than the mission asked for; the bootstrap CI is transparency, not an additional veto.

## Guardrails enforced in code, not just policy
- `ExperimentRecord.changed_variable` is validated to name exactly one variable — no confounded multi-variable experiments.
- `decide_experiment_outcome()` takes `channel` as a required parameter and only ever compares a channel's data against its own history passed in by the caller — validated directly with real-shaped audit data (Finance ~2.4 avg views vs. Luxury ~143.4) proving the same raw value scores oppositely per channel (guardrail #13/#14).
- A single outlier cannot promote a format alone: `two_sample_z_test()`'s variance-aware standard error means one huge value amid an otherwise-flat treatment group inflates variance enough to fail significance — tested directly against a synthetic version of the real Luxury catalog shape (one 1,125-view breakout among a sea of 0-180-view videos).
- `verify_promotion_co_requirements()` (`youtube/v2/experiments.py`) is the explicit gate a caller must pass before acting on a `decide_experiment_outcome()` result — a `result=="promote"` alone is necessary but not sufficient. **Correction to an earlier draft of this section**: it previously asserted this gate was already "enforced ... during Stage A/B," which was not accurate — `decide_experiment_outcome()` had (and still has) no caller anywhere in the codebase, so nothing was actually enforcing anything yet. `verify_promotion_co_requirements()` is new in this pass specifically to close that gap: it requires the promote decision, retention/subscriber-conversion/cost/quality-gate-failure-rate co-requirements (see below), and — while `HUMAN_APPROVAL_REQUIRED=true` — a recorded human approval, all to hold before `.authorized` is `True`. It does not itself compute the four co-requirement booleans (see "Current implementation status" below); it is the AND-gate over them, as real, tested code rather than a documentation-only claim.

## Retention, subscriber conversion, and cost as promotion co-requirements
Per the mission's Phase 6 explicit list, a real promotion decision in production (not just the statistical function in isolation) should also verify: retention not worsening, subscriber conversion not worsening, cost within budget ([COST_MODEL.md](COST_MODEL.md)), and no increase in Quality Gate failure rate — plus, during Stage A/B, a recorded human approval. `verify_promotion_co_requirements()` (`youtube/v2/experiments.py`) is that gate, built and tested in this pass: it takes the `ExperimentDecision`, one pre-computed boolean per co-requirement, and `human_approval_required`/`human_approved`, and returns `PromotionAuthorization(authorized, reasons, checks)` — `authorized` is `True` only when every check passes.

**Current implementation status**: `decide_experiment_outcome()` takes a single `control_scores`/`treatment_scores` pair — the caller is responsible for choosing which metric feeds that comparison (e.g. calling it once for retention, once for subscriber conversion, once for cost-per-video) and passing the resulting booleans into `verify_promotion_co_requirements()`. The underlying statistical machinery (z-test, effect size, bootstrap) is metric-agnostic and already supports being called once per metric. What's **not built in this pass**: automatic computation of the four booleans from live production data (i.e. nothing calls `decide_experiment_outcome()` for retention/subscriber-conversion/cost/quality-gate-failure-rate on a schedule and feeds the results in automatically) — flagged as a follow-up once real multi-metric production data exists to validate against, consistent with this pass's "don't build against a guess" discipline (see [`ARCHITECTURE_REVIEW.md`](ARCHITECTURE_REVIEW.md)). The gate itself, and the requirement that a caller pass through it before acting on a promotion, is real code today, not a plan.

## Analytics completeness
See [`ANALYTICS_COMPLETENESS.md`](ANALYTICS_COMPLETENESS.md) for `compute_analytics_completeness()` — implemented in this pass, made a Stage A blocker.
