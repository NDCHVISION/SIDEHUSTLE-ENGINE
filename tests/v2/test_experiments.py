"""
tests/v2/test_experiments.py
Normalization and experiment-decision tests, including regression tests
grounded in the prior audit's actual observed numbers (Luxury ~60x
Finance/Tech average views) to prove the no-cross-channel-contamination
guardrail holds with real-shaped data, not just synthetic toy numbers.

Run: python -m pytest tests/v2/test_experiments.py -v
"""

import pytest
from v2.experiments import (
    decide_experiment_outcome,
    normalize_performance,
    two_sample_z_test,
)

# Real-shaped data from docs/audits/YOUTUBE_PERFORMANCE_AUDIT.md monthly
# averages: Finance ~2.4 avg views/video overall; Luxury ~143.4.
FINANCE_LIKE_HISTORY = [5.6, 1.1, 1.3, 0.6, 2.0, 4.0, 0.8, 1.5]
LUXURY_LIKE_HISTORY = [142.1, 162.6, 114.1, 173.9, 150.0, 130.0, 621.0, 91.0]


class TestNormalizePerformance:
    def test_finance_video_normalized_against_finance_baseline(self):
        score = normalize_performance(5.0, FINANCE_LIKE_HISTORY)
        assert score.channel_mean == pytest.approx(sum(FINANCE_LIKE_HISTORY) / len(FINANCE_LIKE_HISTORY))
        assert score.z_score > 0  # 5.0 is above Finance's own mean

    def test_same_raw_value_scores_differently_per_channel(self):
        """
        The core guardrail #14 check: the SAME raw view count (say, 100
        views) must score very differently depending on which channel's
        baseline it's normalized against — wildly positive for Finance
        (100 views would be a breakout), near/below-average for Luxury
        (100 views is unremarkable there).
        """
        finance_score = normalize_performance(100.0, FINANCE_LIKE_HISTORY)
        luxury_score = normalize_performance(100.0, LUXURY_LIKE_HISTORY)
        assert finance_score.z_score > luxury_score.z_score
        assert finance_score.z_score > 5  # wildly above Finance's own scale
        assert luxury_score.z_score < 1   # unremarkable on Luxury's own scale

    def test_insufficient_history_returns_neutral_not_crash(self):
        score = normalize_performance(10.0, [])
        assert score.z_score == 0.0
        score2 = normalize_performance(10.0, [5.0])
        assert score2.z_score == 0.0

    def test_zero_variance_history_does_not_divide_by_zero(self):
        score = normalize_performance(5.0, [5.0, 5.0, 5.0])
        assert score.z_score == 0.0


class TestTwoSampleZTest:
    def test_clearly_better_treatment_is_significant(self):
        control = [1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.0, 0.9, 1.1]
        treatment = [3.0, 3.2, 2.9, 3.1, 3.0, 2.8, 3.3, 3.0, 2.9, 3.1]
        result = two_sample_z_test(control, treatment)
        assert result.significant is True
        assert result.treatment_is_better is True

    def test_no_real_difference_is_not_significant(self):
        control = [1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.0]
        treatment = [1.1, 0.9, 1.2, 1.0, 1.1, 0.9, 1.0, 1.2]
        result = two_sample_z_test(control, treatment)
        assert result.significant is False

    def test_insufficient_samples_never_falsely_claims_significance(self):
        result = two_sample_z_test([1.0], [3.0])
        assert result.significant is False
        assert result.p_value == 1.0

    def test_single_outlier_does_not_create_false_significance(self):
        """
        Direct test of guardrail #13: a single breakout value amid an
        otherwise-flat treatment group must not, by itself, produce a
        significant result — this mirrors the real Luxury catalog, where
        one 1,125-view video sits among a sea of 0-180 view videos.
        """
        control = [50.0, 55.0, 48.0, 52.0, 51.0, 49.0]
        treatment_with_one_outlier = [50.0, 53.0, 49.0, 51.0, 1125.0, 48.0]  # one breakout
        result = two_sample_z_test(control, treatment_with_one_outlier)
        # A single huge outlier inflates variance so much the z-test
        # correctly reports LOW confidence, not a false "promote" signal.
        assert result.significant is False


class TestDecideExperimentOutcome:
    def test_continues_testing_below_minimum_sample(self):
        decision = decide_experiment_outcome(
            channel="finance", control_scores=[1.0, 1.1, 0.9],
            treatment_scores=[2.0, 2.1], minimum_sample=10,
        )
        assert decision.result == "continue_testing"

    def test_promotes_clear_winner_with_enough_samples(self):
        control = [1.0] * 12
        treatment = [3.0] * 12
        decision = decide_experiment_outcome(
            channel="tech", control_scores=control, treatment_scores=treatment, minimum_sample=10,
        )
        assert decision.result == "promote"
        assert decision.confidence > 0.9

    def test_cools_down_when_no_significant_difference(self):
        control = [1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.0, 0.9, 1.1]
        treatment = [1.1, 0.9, 1.2, 1.0, 1.1, 0.9, 1.0, 1.2, 1.0, 1.1]
        decision = decide_experiment_outcome(
            channel="finance", control_scores=control, treatment_scores=treatment, minimum_sample=10,
        )
        assert decision.result == "cool_down"

    def test_revises_when_significantly_worse(self):
        control = [3.0] * 12
        treatment = [1.0] * 12
        decision = decide_experiment_outcome(
            channel="finance", control_scores=control, treatment_scores=treatment, minimum_sample=10,
        )
        assert decision.result == "revise"

    def test_retires_after_repeated_revisions(self):
        control = [3.0] * 12
        treatment = [1.0] * 12
        decision = decide_experiment_outcome(
            channel="finance", control_scores=control, treatment_scores=treatment,
            minimum_sample=10, prior_revise_count=2,
        )
        assert decision.result == "retire"

    def test_single_breakout_alone_cannot_promote(self):
        """
        The full end-to-end guardrail #13 regression: even with enough raw
        SAMPLE COUNT, a treatment group dominated by one outlier doesn't
        promote, because the significance test itself doesn't fire.
        """
        control = [50.0] * 12
        treatment = [50.0, 48.0, 52.0, 49.0, 51.0, 1125.0, 48.0, 50.0, 49.0, 51.0, 50.0, 48.0]
        decision = decide_experiment_outcome(
            channel="luxury", control_scores=control, treatment_scores=treatment, minimum_sample=10,
        )
        assert decision.result != "promote"

    def test_channel_name_is_recorded_in_reasoning_never_cross_contaminated(self):
        decision = decide_experiment_outcome(
            channel="finance", control_scores=[1.0] * 12, treatment_scores=[3.0] * 12, minimum_sample=10,
        )
        assert "finance" in decision.reasoning
        assert "luxury" not in decision.reasoning
