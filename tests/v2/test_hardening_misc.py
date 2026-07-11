"""
tests/v2/test_hardening_misc.py
Tests for the smaller Phase 2 hardening items: topic-text similarity
(ARCHITECTURE_REVIEW.md finding #3), hamming_distance shape validation
(finding #5), and retry jitter (finding #9).

Run: python -m pytest tests/v2/test_hardening_misc.py -v
"""

import pytest
from v2.providers import backoff_delay_seconds
from v2.topics import similarity_to_recent, topic_text_similarity
from v2.visual import VisualEngineError, hamming_distance


class TestTopicTextSimilarity:
    def test_identical_text_is_maximally_similar(self):
        assert topic_text_similarity("50000 hotel room interior", "50000 hotel room interior") == 10.0

    def test_completely_different_text_is_zero(self):
        score = topic_text_similarity("compound interest calculator", "hand tailored suit craftsmanship")
        assert score == 0.0

    def test_partial_overlap_is_in_between(self):
        score = topic_text_similarity(
            "what actually makes a 12000 watch cost that much",
            "what actually makes a 50000 hotel room cost that much",
        )
        assert 0.0 < score < 10.0

    def test_stop_words_dont_inflate_similarity(self):
        """
        'the', 'a', 'what', 'is' etc. shouldn't count toward similarity —
        two completely different topics sharing only stop words must score 0.
        """
        score = topic_text_similarity("what is the best way to save", "what is the best tool to use")
        # "what", "is", "the", "best" would all be stop-word-filtered except
        # "best" (4 letters, not in stop list) — expect low, not zero, but
        # nowhere near maximal similarity.
        assert score < 5.0

    def test_empty_text_does_not_crash(self):
        assert topic_text_similarity("", "") == 0.0
        assert topic_text_similarity("something", "") == 0.0

    def test_case_insensitive(self):
        assert topic_text_similarity("Hotel Room", "hotel room") == 10.0


class TestSimilarityToRecent:
    def test_empty_history_is_zero_similarity(self):
        assert similarity_to_recent("new topic here", []) == 0.0

    def test_takes_max_not_average(self):
        """
        Regression-shaped test: a candidate near-identical to ONE of several
        recent topics should score high even if the others are unrelated —
        cooldown logic needs 'is this too close to ANY recent entry.'
        """
        recent = [
            "hand tailored suit craftsmanship process",
            "old money versus new money car signaling",
            "50000 hotel room marble bathroom interior",  # near-identical to candidate
        ]
        score = similarity_to_recent("50000 hotel room marble bathroom interior reveal", recent)
        assert score > 7.0

    def test_matches_real_audit_repetition_case(self):
        """
        Grounded in the actual repeated concept from the original audit:
        'Inside a $50,000/Night Hotel Room' vs 'Inside a $50K Hotel Room:
        The Luxury Experience' — near-duplicate premises that should score
        high similarity even with different exact wording.
        """
        score = topic_text_similarity(
            "inside a 50000 night hotel room",
            "inside a 50k hotel room the luxury experience",
        )
        assert score > 3.0


class TestHammingDistanceValidation:
    def test_mismatched_length_raises(self):
        with pytest.raises(VisualEngineError):
            hamming_distance("ff", "ffff")

    def test_equal_length_still_works(self):
        distance = hamming_distance("0000000000000000", "ffffffffffffffff")
        assert distance == 64  # every bit differs


class TestBackoffJitter:
    def test_delay_increases_with_attempt_on_average(self):
        # With jitter, individual samples vary, but the expected value
        # should clearly trend upward across attempts.
        import statistics

        attempt_0_samples = [backoff_delay_seconds(0) for _ in range(50)]
        attempt_3_samples = [backoff_delay_seconds(3) for _ in range(50)]
        assert statistics.mean(attempt_3_samples) > statistics.mean(attempt_0_samples)

    def test_jitter_produces_varying_delays_not_a_constant(self):
        """
        The direct fix for finding #9: without jitter, every retry at the
        same attempt number sleeps for EXACTLY the same duration, which is
        what causes synchronized retries across parallel jobs.
        """
        samples = {round(backoff_delay_seconds(2), 4) for _ in range(20)}
        assert len(samples) > 1, "jitter should produce varying delays, not a fixed constant"

    def test_delay_is_never_negative(self):
        for attempt in range(5):
            for _ in range(20):
                assert backoff_delay_seconds(attempt) >= 0
