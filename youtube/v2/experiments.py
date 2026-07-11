"""
youtube/v2/experiments.py
Normalization and promote/continue/revise/cool_down/retire decision logic.

Guardrail #13 ("do not let one successful outlier dominate the learning
algorithm") and guardrail #14 ("do not let one channel's learnings
overwrite another channel's identity") are enforced here as code, not just
policy: normalize_performance() only ever compares a channel's data to its
OWN rolling baseline, and decide_experiment_outcome() requires both a
minimum sample size AND statistical significance before declaring a winner.

Uses only stdlib (statistics, math) — no new dependency for a two-sample
z-test.

See docs/v2/ANALYTICS_AND_EXPERIMENTATION.md.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import Literal

ExperimentResult = Literal["pending", "promote", "continue_testing", "revise", "cool_down", "retire"]

DEFAULT_ALPHA = 0.05  # statistical significance threshold (p-value)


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


@dataclass
class ExperimentDecision:
    result: ExperimentResult
    confidence: float  # 1 - p_value, only meaningful when significant
    reasoning: str


def decide_experiment_outcome(
    channel: str,
    control_scores: list[float],
    treatment_scores: list[float],
    minimum_sample: int,
    prior_revise_count: int = 0,
    alpha: float = DEFAULT_ALPHA,
) -> ExperimentDecision:
    """
    The core promote/continue_testing/revise/cool_down/retire logic.
    `channel` is required and used only for the reasoning string — this
    function is called once per channel's own experiment, never comparing
    across channels (guardrail #14 enforced by call-site discipline: the
    caller must never pass one channel's scores as another's control).
    """
    total_n = len(treatment_scores)
    if total_n < minimum_sample:
        return ExperimentDecision(
            result="continue_testing", confidence=0.0,
            reasoning=f"[{channel}] treatment n={total_n} < minimum_sample={minimum_sample}; insufficient data.",
        )

    test = two_sample_z_test(control_scores, treatment_scores, alpha=alpha)

    if not test.significant:
        return ExperimentDecision(
            result="cool_down", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] no significant difference (p={test.p_value:.3f} >= alpha={alpha}); "
                f"control_mean={test.control_mean:.2f}, treatment_mean={test.treatment_mean:.2f}."
            ),
        )

    if test.treatment_is_better:
        return ExperimentDecision(
            result="promote", confidence=1 - test.p_value,
            reasoning=(
                f"[{channel}] treatment significantly outperforms control "
                f"(p={test.p_value:.3f}, treatment_mean={test.treatment_mean:.2f} > control_mean={test.control_mean:.2f})."
            ),
        )

    # Treatment significantly worse than control
    if prior_revise_count >= 2:
        return ExperimentDecision(
            result="retire", confidence=1 - test.p_value,
            reasoning=f"[{channel}] treatment significantly underperforms and has already been revised {prior_revise_count}x — retiring.",
        )
    return ExperimentDecision(
        result="revise", confidence=1 - test.p_value,
        reasoning=(
            f"[{channel}] treatment significantly underperforms control "
            f"(p={test.p_value:.3f}, treatment_mean={test.treatment_mean:.2f} < control_mean={test.control_mean:.2f})."
        ),
    )
