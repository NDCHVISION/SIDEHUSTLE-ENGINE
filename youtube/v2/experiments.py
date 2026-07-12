"""
youtube/v2/experiments.py
Normalization and promote/continue/revise/cool_down/retire decision logic.

Guardrail #13 ("do not let one successful outlier dominate the learning
algorithm") and guardrail #14 ("do not let one channel's learnings
overwrite another channel's identity") are enforced here as code, not just
policy: normalize_performance() only ever compares a channel's data to its
OWN rolling baseline, and decide_experiment_outcome() requires a minimum
sample size, statistical significance, AND a minimum practical effect size
before declaring a winner (see docs/v2/ARCHITECTURE_REVIEW.md finding #7 —
promoting on p-value alone lets a large-enough sample turn a practically
meaningless difference into a "significant" one).

bootstrap_confidence_interval() is offered as a second, non-parametric
check alongside the z-test — view-count-derived data is typically
right-skewed (count-like), and a percentile bootstrap doesn't assume the
roughly-normal sampling distribution the z-test relies on. Both are
reported; decide_experiment_outcome() requires the z-test's significance
AND the effect-size gate, and surfaces the bootstrap CI in the reasoning
for a human reviewing the decision to sanity-check against.

Uses only stdlib (statistics, math, random) — no new dependency.

See docs/v2/ANALYTICS_AND_EXPERIMENTATION.md.
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass
from typing import Literal, Optional

ExperimentResult = Literal["pending", "promote", "continue_testing", "revise", "cool_down", "retire"]

DEFAULT_ALPHA = 0.05  # statistical significance threshold (p-value)

# Minimum relative lift (treatment vs control mean, as a fraction) required
# on top of statistical significance before promotion/revision fires.
# "Never promote based on statistical significance alone" — this is that
# rule as an executable gate, not just a docstring.
DEFAULT_MIN_RELATIVE_EFFECT = 0.05  # 5%


@dataclass
class NormalizedScore:
    raw_value: float
    channel_mean: float
    channel_stddev: float
    z_score: float


def normalize_performance(value: float, channel_history: list[float]) -> NormalizedScore:
    """
    Channel-relative z-score. A Finance video is judged against Finance's
    own rolling distribution, never against Luxury's — this is the direct
    mechanism preventing Luxury's ~60x higher absolute views (confirmed,
    docs/audits/YOUTUBE_PERFORMANCE_AUDIT.md) from teaching Finance/Tech
    the wrong lessons.
    """
    if len(channel_history) < 2:
        # Not enough history to compute a meaningful stddev — return a
        # neutral z-score rather than dividing by zero or fabricating spread.
        mean = channel_history[0] if channel_history else value
        return NormalizedScore(raw_value=value, channel_mean=mean, channel_stddev=0.0, z_score=0.0)

    mean = statistics.mean(channel_history)
    stddev = statistics.stdev(channel_history)
    if stddev == 0:
        return NormalizedScore(raw_value=value, channel_mean=mean, channel_stddev=0.0, z_score=0.0)

    z = (value - mean) / stddev
    return NormalizedScore(raw_value=value, channel_mean=mean, channel_stddev=stddev, z_score=z)


@dataclass
class SignificanceTestResult:
    control_mean: float
    treatment_mean: float
    control_n: int
    treatment_n: int
    z_statistic: float
    p_value: float
    significant: bool
    treatment_is_better: bool


def _normal_cdf(x: float) -> float:
    """Standard normal CDF via the error function (stdlib math.erf — no scipy needed)."""
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def two_sample_z_test(control: list[float], treatment: list[float], alpha: float = DEFAULT_ALPHA) -> SignificanceTestResult:
    """
    Two-sample z-test comparing control vs. treatment normalized scores.
    Requires >=2 samples per group (else returns a non-significant result
    rather than raising, since "not enough data yet" is a valid state, not
    an error) — real math, not a placeholder that always says "promote."
    """
    if len(control) < 2 or len(treatment) < 2:
        return SignificanceTestResult(
            control_mean=statistics.mean(control) if control else 0.0,
            treatment_mean=statistics.mean(treatment) if treatment else 0.0,
            control_n=len(control), treatment_n=len(treatment),
            z_statistic=0.0, p_value=1.0, significant=False, treatment_is_better=False,
        )

    control_mean = statistics.mean(control)
    treatment_mean = statistics.mean(treatment)
    control_var = statistics.variance(control)
    treatment_var = statistics.variance(treatment)

    se = math.sqrt(control_var / len(control) + treatment_var / len(treatment))
    if se == 0:
        # Both groups have zero internal variance (e.g. identical repeated
        # values). If the means are also equal, there's genuinely no
        # difference (z=0). If the means differ, the groups are perfectly
        # separated — that's maximally significant, not "no evidence of
        # difference." Treating se==0-with-different-means as z=0 was a
        # real bug: it silently reported "cool_down" for a textbook-clear
        # winner just because neither group happened to have any spread.
        if treatment_mean == control_mean:
            z = 0.0
        else:
            z = math.inf if treatment_mean > control_mean else -math.inf
    else:
        z = (treatment_mean - control_mean) / se

    # Two-tailed p-value
    if math.isinf(z):
        p_value = 0.0
    else:
        p_value = 2 * (1 - _normal_cdf(abs(z)))
    significant = p_value < alpha

    return SignificanceTestResult(
        control_mean=control_mean, treatment_mean=treatment_mean,
        control_n=len(control), treatment_n=len(treatment),
        z_statistic=z, p_value=p_value, significant=significant,
        treatment_is_better=treatment_mean > control_mean,
    )


# ---------------------------------------------------------------------------
# Effect size — the "meaningful practical improvement" half of the gate
# ---------------------------------------------------------------------------

@dataclass
class EffectSize:
    cohens_d: float           # standardized mean difference (0.2 small / 0.5 medium / 0.8 large, conventionally)
    relative_lift: float      # (treatment_mean - control_mean) / |control_mean|, as a fraction
    meaningful: bool          # relative_lift magnitude >= the configured minimum


def compute_effect_size(
    control: list[float],
    treatment: list[float],
    min_relative_effect: float = DEFAULT_MIN_RELATIVE_EFFECT,
) -> EffectSize:
    """
    Cohen's d for the standard statistical view; relative_lift for the
    business-readable view (a dashboard showing "+5.2%" means more to a
    non-statistician than "d=0.31"). Both are computed; `meaningful` gates
    on relative_lift since that's the more interpretable number for this
    system's actual audience (docs/v2/DASHBOARD_SPEC.md).
    """
    control_mean = statistics.mean(control) if control else 0.0
    treatment_mean = statistics.mean(treatment) if treatment else 0.0

    if len(control) >= 2 and len(treatment) >= 2:
        control_var = statistics.variance(control)
        treatment_var = statistics.variance(treatment)
        pooled_n = len(control) + len(treatment) - 2
        pooled_var = ((len(control) - 1) * control_var + (len(treatment) - 1) * treatment_var) / pooled_n if pooled_n > 0 else 0.0
        pooled_sd = math.sqrt(pooled_var) if pooled_var > 0 else 0.0
        cohens_d = (treatment_mean - control_mean) / pooled_sd if pooled_sd > 0 else (
            math.inf if treatment_mean != control_mean else 0.0
        )
    else:
        cohens_d = 0.0

    if control_mean == 0:
        relative_lift = math.inf if treatment_mean > 0 else (0.0 if treatment_mean == 0 else -math.inf)
    else:
        relative_lift = (treatment_mean - control_mean) / abs(control_mean)

    meaningful = abs(relative_lift) >= min_relative_effect if math.isfinite(relative_lift) else True

    return EffectSize(cohens_d=cohens_d, relative_lift=relative_lift, meaningful=meaningful)


# ---------------------------------------------------------------------------
# Bootstrap confidence interval — non-parametric alternative/supplement to
# the z-test, more robust to the right-skewed shape typical of view-count
# data (doesn't assume a roughly-normal sampling distribution).
# ---------------------------------------------------------------------------

@dataclass
class BootstrapResult:
    point_estimate: float          # observed treatment_mean - control_mean
    ci_low: float
    ci_high: float
    confidence_level: float
    excludes_zero: bool            # CI doesn't straddle 0 => a real (non-parametric) signal of a difference
    n_resamples: int


def bootstrap_confidence_interval(
    control: list[float],
    treatment: list[float],
    confidence_level: float = 0.95,
    n_resamples: int = 2000,
    rng: Optional[random.Random] = None,
) -> BootstrapResult:
    """
    Percentile bootstrap on the difference of means. Resamples each group
    with replacement n_resamples times, computes the mean difference each
    time, and reports the percentile interval — no normality assumption,
    unlike two_sample_z_test.

    `rng` is injectable for deterministic tests; defaults to a fresh
    random.Random() so production calls get real randomness without a
    caller having to think about seeding.
    """
    rng = rng or random.Random()

    if len(control) < 2 or len(treatment) < 2:
        point = (statistics.mean(treatment) if treatment else 0.0) - (statistics.mean(control) if control else 0.0)
        return BootstrapResult(
            point_estimate=point, ci_low=point, ci_high=point,
            confidence_level=confidence_level, excludes_zero=False, n_resamples=0,
        )

    point_estimate = statistics.mean(treatment) - statistics.mean(control)

    diffs = []
    for _ in range(n_resamples):
        resampled_control = rng.choices(control, k=len(control))
        resampled_treatment = rng.choices(treatment, k=len(treatment))
        diffs.append(statistics.mean(resampled_treatment) - statistics.mean(resampled_control))

    diffs.sort()
    alpha = 1 - confidence_level
    low_idx = int((alpha / 2) * n_resamples)
    high_idx = int((1 - alpha / 2) * n_resamples) - 1
    high_idx = min(high_idx, n_resamples - 1)
    ci_low = diffs[low_idx]
    ci_high = diffs[high_idx]

    return BootstrapResult(
        point_estimate=point_estimate, ci_low=ci_low, ci_high=ci_high,
        confidence_level=confidence_level, excludes_zero=(ci_low > 0 or ci_high < 0),
        n_resamples=n_resamples,
    )


@dataclass
class ExperimentDecision:
    result: ExperimentResult
    confidence: float  # 1 - p_value, only meaningful when significant
    reasoning: str
    effect_size: "EffectSize | None" = None
    bootstrap: "BootstrapResult | None" = None


def decide_experiment_outcome(
    channel: str,
    control_scores: list[float],
    treatment_scores: list[float],
    minimum_sample: int,
    prior_revise_count: int = 0,
    alpha: float = DEFAULT_ALPHA,
    min_relative_effect: float = DEFAULT_MIN_RELATIVE_EFFECT,
    run_bootstrap: bool = True,
    rng: Optional[random.Random] = None,
) -> ExperimentDecision:
    """
    The core promote/continue_testing/revise/cool_down/retire logic.
    `channel` is required and used only for the reasoning string — this
    function is called once per channel's own experiment, never comparing
    across channels (guardrail #14 enforced by call-site discipline: the
    caller must never pass one channel's scores as another's control).

    Promotion (or a "revise" verdict on the losing side) requires BOTH:
      1. Statistical significance (two_sample_z_test, p < alpha), AND
      2. A meaningful practical effect (relative_lift magnitude >=
         min_relative_effect) — see docs/v2/ARCHITECTURE_REVIEW.md
         finding #7. A large sample making a 0.3% difference "significant"
         no longer promotes on its own.

    The bootstrap CI is computed (unless run_bootstrap=False, e.g. to keep
    high-volume unit tests fast) and attached to the decision for a human
    reviewer to cross-check against the z-test's parametric result — it
    does not itself gate the decision, since requiring three-way agreement
    would make the gate stricter than the mission asked for; it's
    transparency, not an additional blocker.
    """
    total_n = len(treatment_scores)
    if total_n < minimum_sample:
        return ExperimentDecision(
            result="continue_testing", confidence=0.0,
            reasoning=f"[{channel}] treatment n={total_n} < minimum_sample={minimum_sample}; insufficient data.",
        )

    test = two_sample_z_test(control_scores, treatment_scores, alpha=alpha)
    effect = compute_effect_size(control_scores, treatment_scores, min_relative_effect=min_relative_effect)
    bootstrap = (
        bootstrap_confidence_interval(control_scores, treatment_scores, rng=rng)
        if run_bootstrap else None
    )
    bootstrap_note = (
        f" Bootstrap 95% CI on the mean difference: [{bootstrap.ci_low:.2f}, {bootstrap.ci_high:.2f}]"
        f" ({'excludes' if bootstrap.excludes_zero else 'includes'} zero)."
        if bootstrap else ""
    )

    if not test.significant:
        return ExperimentDecision(
            result="cool_down", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] no significant difference (p={test.p_value:.3f} >= alpha={alpha}); "
                f"control_mean={test.control_mean:.2f}, treatment_mean={test.treatment_mean:.2f}."
                f"{bootstrap_note}"
            ),
            effect_size=effect, bootstrap=bootstrap,
        )

    if not effect.meaningful:
        return ExperimentDecision(
            result="cool_down", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] statistically significant (p={test.p_value:.3f}) but relative lift "
                f"{effect.relative_lift:+.1%} is below the {min_relative_effect:.0%} practical-significance "
                f"threshold — not promoting on statistical significance alone."
                f"{bootstrap_note}"
            ),
            effect_size=effect, bootstrap=bootstrap,
        )

    if test.treatment_is_better:
        return ExperimentDecision(
            result="promote", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] treatment significantly outperforms control "
                f"(p={test.p_value:.3f}, relative lift {effect.relative_lift:+.1%}, "
                f"treatment_mean={test.treatment_mean:.2f} > control_mean={test.control_mean:.2f})."
                f"{bootstrap_note}"
            ),
            effect_size=effect, bootstrap=bootstrap,
        )

    # Treatment significantly worse than control, by a meaningful margin
    if prior_revise_count >= 2:
        return ExperimentDecision(
            result="retire", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] treatment significantly underperforms (relative lift {effect.relative_lift:+.1%}) "
                f"and has already been revised {prior_revise_count}x — retiring.{bootstrap_note}"
            ),
            effect_size=effect, bootstrap=bootstrap,
        )
    return ExperimentDecision(
        result="revise", confidence=1 - test.p_value,
        reasoning=(
            f"[{channel}] treatment significantly underperforms control "
            f"(p={test.p_value:.3f}, relative lift {effect.relative_lift:+.1%}, "
            f"treatment_mean={test.treatment_mean:.2f} < control_mean={test.control_mean:.2f})."
            f"{bootstrap_note}"
        ),
        effect_size=effect, bootstrap=bootstrap,
    )


# ---------------------------------------------------------------------------
# Promotion co-requirements gate (docs/v2/ANALYTICS_AND_EXPERIMENTATION.md,
# "Retention, subscriber conversion, and cost as promotion co-requirements").
#
# decide_experiment_outcome() returning result="promote" means the format
# beat its control on this system's own statistical+effect-size test — it
# says nothing about retention, subscriber conversion, cost, quality-gate
# failure rate, or whether a human has actually signed off. Any caller
# intending to apply a "promote" decision to production behavior MUST pass
# through verify_promotion_co_requirements() first and check `.authorized`.
# This closes a real doc/code gap found in this pass: an earlier draft of
# ANALYTICS_AND_EXPERIMENTATION.md asserted this gate was enforced when no
# such gate existed in code at all (decide_experiment_outcome() has no
# caller anywhere in the codebase yet, and nothing checked
# HUMAN_APPROVAL_REQUIRED before this function was added).
# ---------------------------------------------------------------------------

@dataclass
class CoRequirementCheck:
    name: str
    passed: bool
    detail: str


@dataclass
class PromotionAuthorization:
    authorized: bool
    reasons: list[str]
    checks: list[CoRequirementCheck]


def verify_promotion_co_requirements(
    decision: ExperimentDecision,
    retention_not_worsening: bool,
    subscriber_conversion_not_worsening: bool,
    cost_within_budget: bool,
    quality_gate_failure_rate_not_increased: bool,
    human_approval_required: bool,
    human_approved: bool = False,
) -> PromotionAuthorization:
    """
    The explicit gate a caller must pass before acting on `decision`.

    This function does not itself measure retention/subscriber-conversion/
    cost/quality-gate-failure-rate — that requires real per-metric
    comparison logic against production data this system does not yet have
    wired end-to-end for combined multi-metric promotion (see
    ANALYTICS_AND_EXPERIMENTATION.md's "Current implementation status"
    note). Each pre-computed boolean is the caller's own comparison result
    for that one metric (e.g. "did retention on the treatment group not
    drop vs. control's baseline"). What this function DOES enforce, as
    real code: a "promote" decision is not, by itself, sufficient —
    ALL of the co-requirements plus (while human_approval_required=True)
    an actual recorded human approval must also hold.
    """
    checks = [
        CoRequirementCheck(
            "statistical_and_practical_promote",
            decision.result == "promote",
            f"decide_experiment_outcome() result={decision.result!r} (need 'promote')",
        ),
        CoRequirementCheck(
            "retention_not_worsening", retention_not_worsening,
            "treatment retention vs. control baseline",
        ),
        CoRequirementCheck(
            "subscriber_conversion_not_worsening", subscriber_conversion_not_worsening,
            "treatment subscriber-conversion vs. control baseline",
        ),
        CoRequirementCheck(
            "cost_within_budget", cost_within_budget,
            "per-video cost vs. docs/v2/COST_MODEL.md budget",
        ),
        CoRequirementCheck(
            "quality_gate_failure_rate_not_increased", quality_gate_failure_rate_not_increased,
            "treatment Quality Gate rejection rate vs. control baseline",
        ),
    ]
    if human_approval_required:
        checks.append(CoRequirementCheck(
            "human_approved", human_approved,
            "HUMAN_APPROVAL_REQUIRED=true and no recorded human approval for this promotion",
        ))

    failed = [c for c in checks if not c.passed]
    authorized = len(failed) == 0
    reasons = (
        [f"{c.name}: {c.detail}" for c in failed] if failed
        else ["All promotion co-requirements satisfied."]
    )
    return PromotionAuthorization(authorized=authorized, reasons=reasons, checks=checks)
