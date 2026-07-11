"""
tests/v2/test_experiments_hardening.py
Tests for the Phase 3 statistics hardening: effect size, bootstrap
confidence intervals, and the dual-criteria (significance AND practical
effect) promotion gate.

Run: python -m pytest tests/v2/test_experiments_hardening.py -v
"""

import random

import pytest
from v2.experiments import (
    DEFAULT_MIN_RELATIVE_EFFECT,
    bootstrap_confidence_interval,
    compute_effect_size,
    decide_experiment_outcome,
)


class TestEffectSize:
    def test_large_relative_lift_is_meaningful(self):
        control = [50.0] * 10
        treatment = [100.0] * 10
        effect = compute_effect_size(control, treatment)
        assert effect.relative_lift == pytest.approx(1.0)  # +100%
        assert effect.meaningful is True

    def test_tiny_relative_lift_is_not_meaningful(self):
        """
        This is the exact scenario ARCHITECTURE_REVIEW.md finding #7
        describes: a real but practically negligible difference.
        """
        control = [100.0] * 10
        treatment = [100.3] * 10  # 0.3% lift — statistically real if n is huge, practically nothing
        effect = compute_effect_size(control, treatment, min_relative_effect=0.05)
        assert abs(effect.relative_lift) < 0.05
        assert effect.meaningful is False

    def test_negative_lift_computed_correctly(self):
        control = [100.0] * 10
        treatment = [70.0] * 10
        effect = compute_effect_size(control, treatment)
        assert effect.relative_lift == pytest.approx(-0.3)
        assert effect.meaningful is True

    def test_cohens_d_is_zero_for_identical_distributions(self):
        control = [10.0, 12.0, 8.0, 11.0, 9.0]
        treatment = [10.0, 12.0, 8.0, 11.0, 9.0]
        effect = compute_effect_size(control, treatment)
        assert effect.cohens_d == pytest.approx(0.0)

    def test_cohens_d_is_large_for_well_separated_groups(self):
        control = [10.0, 10.1, 9.9, 10.0, 10.1]
        treatment = [20.0, 20.1, 19.9, 20.0, 20.1]
        effect = compute_effect_size(control, treatment)
        assert effect.cohens_d > 0.8  # conventionally "large"

    def test_zero_control_mean_handled_without_crash(self):
        effect = compute_effect_size([0.0, 0.0], [5.0, 5.0])
        assert effect.relative_lift == float("inf")
        assert effect.meaningful is True

    def test_both_zero_is_not_meaningful(self):
        effect = compute_effect_size([0.0, 0.0], [0.0, 0.0])
        assert effect.relative_lift == 0.0
        assert effect.meaningful is False


class TestBootstrapConfidenceInterval:
    def test_deterministic_with_seeded_rng(self):
        control = [1.0, 2.0, 1.5, 1.8, 1.2, 2.1, 1.9, 1.6]
        treatment = [3.0, 3.2, 2.9, 3.1, 3.0, 2.8, 3.3, 3.0]
        rng1 = random.Random(42)
        rng2 = random.Random(42)
        result1 = bootstrap_confidence_interval(control, treatment, rng=rng1)
        result2 = bootstrap_confidence_interval(control, treatment, rng=rng2)
        assert result1.ci_low == result2.ci_low
        assert result1.ci_high == result2.ci_high

    def test_clear_difference_excludes_zero(self):
        control = [1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.0, 0.9, 1.1]
        treatment = [3.0, 3.2, 2.9, 3.1, 3.0, 2.8, 3.3, 3.0, 2.9, 3.1]
        result = bootstrap_confidence_interval(control, treatment, rng=random.Random(1))
        assert result.excludes_zero is True
        assert result.ci_low > 0

    def test_no_real_difference_includes_zero(self):
        control = [1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.0]
        treatment = [1.1, 0.9, 1.2, 1.0, 1.1, 0.9, 1.0, 1.2]
        result = bootstrap_confidence_interval(control, treatment, rng=random.Random(1))
        assert result.excludes_zero is False

    def test_insufficient_data_does_not_crash(self):
        result = bootstrap_confidence_interval([1.0], [3.0])
        assert result.n_resamples == 0

    def test_point_estimate_matches_raw_mean_difference(self):
        control = [1.0, 2.0, 3.0]
        treatment = [4.0, 5.0, 6.0]
        result = bootstrap_confidence_interval(control, treatment, rng=random.Random(1))
        assert result.point_estimate == pytest.approx(3.0)


class TestDualCriteriaPromotion:
    """
    Direct regression tests for 'never promote based on statistical
    significance alone' (ARCHITECTURE_REVIEW.md finding #7 / the mission's
    explicit Phase 3 instruction).
    """

    def test_statistically_significant_but_tiny_effect_does_not_promote(self):
        # Large, low-variance samples with a genuinely tiny difference —
        # would be "significant" under the z-test alone.
        control = [100.0 + (i % 3) * 0.01 for i in range(30)]
        treatment = [100.2 + (i % 3) * 0.01 for i in range(30)]  # ~0.2% lift
        decision = decide_experiment_outcome(
            channel="finance", control_scores=control, treatment_scores=treatment,
            minimum_sample=10, min_relative_effect=0.05, run_bootstrap=False,
        )
        assert decision.result != "promote"
        assert decision.effect_size is not None
        assert decision.effect_size.meaningful is False

    def test_significant_and_meaningful_effect_promotes(self):
        control = [50.0] * 15
        treatment = [80.0] * 15  # +60%, clearly meaningful
        decision = decide_experiment_outcome(
            channel="tech", control_scores=control, treatment_scores=treatment,
            minimum_sample=10, run_bootstrap=False,
        )
        assert decision.result == "promote"
        assert decision.effect_size.meaningful is True

    def test_reasoning_explains_why_significance_alone_was_not_enough(self):
        control = [100.0 + (i % 3) * 0.01 for i in range(30)]
        treatment = [100.2 + (i % 3) * 0.01 for i in range(30)]
        decision = decide_experiment_outcome(
            channel="finance", control_scores=control, treatment_scores=treatment,
            minimum_sample=10, min_relative_effect=0.05, run_bootstrap=False,
        )
        assert "practical-significance" in decision.reasoning or "significance alone" in decision.reasoning

    def test_effect_size_and_bootstrap_attached_to_every_decision(self):
        decision = decide_experiment_outcome(
            channel="luxury", control_scores=[50.0] * 12, treatment_scores=[80.0] * 12,
            minimum_sample=10,
        )
        assert decision.effect_size is not None
        assert decision.bootstrap is not None  # run_bootstrap defaults True

    def test_bootstrap_can_be_disabled_for_speed(self):
        decision = decide_experiment_outcome(
            channel="luxury", control_scores=[50.0] * 12, treatment_scores=[80.0] * 12,
            minimum_sample=10, run_bootstrap=False,
        )
        assert decision.bootstrap is None

    def test_default_threshold_is_five_percent(self):
        assert DEFAULT_MIN_RELATIVE_EFFECT == 0.05
