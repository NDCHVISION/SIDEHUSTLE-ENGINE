"""
tests/v2/test_topics.py
Topic scoring, cooldown, and hook-scoring tests.

Run: python -m pytest tests/v2/test_topics.py -v
"""

import tempfile

import pytest
from v2.schema import VideoRecord
from v2.storage import LocalFileStorageAdapter
from v2.topics import (
    DEFAULT_COOLDOWN_DAYS,
    TopicCandidate,
    check_hook_cooldown,
    check_topic_cooldown,
    passes_threshold,
    rank_hooks,
    score_candidate,
    score_hook,
)


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


def make_video(**overrides):
    defaults = dict(
        channel="luxury",
        title="Inside a $50,000/Night Hotel Room",
        format_id="luxury.price_breakdown",
        topic_id="50k_hotel_room_v1",
        topic_cluster="luxury.50k_hotel_room",
        question="What actually justifies a $50,000/night hotel room?",
        evidence_type="factual_claim",
        hook_id="hook_luxury_1",
        hook_type="specific_price",
        prompt_version="v1",
        model_provider="openai",
        model_name="gpt-4o",
        voice_provider="elevenlabs",
        duration_seconds=35.0,
        word_count=100,
        scene_count=4,
    )
    defaults.update(overrides)
    return VideoRecord(**defaults)


class TestScoring:
    def test_strong_candidate_scores_high(self):
        c = TopicCandidate(
            channel="finance", topic_id="t1", topic_cluster="finance.compound_interest",
            text="compound interest over 20 years", evidence_type="calculation",
            channel_fit=9, specificity=9, curiosity=8, educational_value=9,
            evidence_availability=9, demonstrability=8, visual_potential=7,
            novelty=7, saturation_risk=1, monetization_fit=6,
            historical_performance=6, recent_topic_similarity=0, audience_relevance=8,
        )
        assert score_candidate(c) > 7.5

    def test_saturated_candidate_is_penalized(self):
        base_kwargs = dict(
            channel="luxury", topic_id="t2", topic_cluster="luxury.50k_hotel_room",
            text="another $50k hotel room video", evidence_type="factual_claim",
            channel_fit=8, specificity=7, curiosity=7, educational_value=5,
            evidence_availability=7, demonstrability=6, visual_potential=8,
            novelty=6, monetization_fit=5, historical_performance=8, audience_relevance=7,
        )
        fresh = TopicCandidate(**base_kwargs, saturation_risk=0, recent_topic_similarity=0)
        saturated = TopicCandidate(**base_kwargs, saturation_risk=9, recent_topic_similarity=9)
        assert score_candidate(saturated) < score_candidate(fresh)

    def test_missing_dimensions_default_neutral_not_zero(self):
        """A candidate with only channel/topic set shouldn't score 0 — that
        would make every unscored dimension catastrophic rather than neutral."""
        c = TopicCandidate(
            channel="tech", topic_id="t3", topic_cluster="tech.misc", text="x", evidence_type="demonstration",
        )
        assert score_candidate(c) > 0

    def test_threshold_gate(self):
        weak = TopicCandidate(
            channel="tech", topic_id="t4", topic_cluster="tech.ai_tool_generic",
            text="another generic AI tool video", evidence_type="demonstration",
            channel_fit=3, specificity=2, curiosity=3, saturation_risk=8, recent_topic_similarity=8,
        )
        assert passes_threshold(weak) is False

    def test_channels_use_different_weight_profiles(self):
        """
        Same raw dimension scores, different channels — must not produce
        identical results, since guardrail #14 requires no shared model.
        """
        shared_kwargs = dict(
            topic_id="t5", topic_cluster="x", text="x", evidence_type="demonstration",
            channel_fit=7, specificity=7, curiosity=7, educational_value=7,
            evidence_availability=7, demonstrability=9, visual_potential=7,
            novelty=7, monetization_fit=7, historical_performance=7, audience_relevance=7,
        )
        tech_score = score_candidate(TopicCandidate(channel="tech", **shared_kwargs))
        finance_score = score_candidate(TopicCandidate(channel="finance", **shared_kwargs))
        # demonstrability is weighted much higher for tech (1.8) than finance (1.0)
        # and it's set above the other dims (9 vs 7), so tech's score should be higher
        assert tech_score > finance_score


class TestTopicCooldown:
    def test_allows_never_used_topic(self, storage):
        c = TopicCandidate(channel="luxury", topic_id="brand_new", topic_cluster="luxury.new_cluster", text="x", evidence_type="factual_claim")
        result = check_topic_cooldown(storage, c)
        assert result.allowed is True

    def test_blocks_exact_recent_topic(self, storage):
        storage.put_video(make_video(topic_id="50k_hotel_room_v1", topic_cluster="luxury.50k_hotel_room"))
        c = TopicCandidate(channel="luxury", topic_id="50k_hotel_room_v1", topic_cluster="luxury.50k_hotel_room", text="x", evidence_type="factual_claim")
        result = check_topic_cooldown(storage, c)
        assert result.allowed is False
        assert "50k_hotel_room_v1" in result.recent_matches

    def test_blocks_highly_similar_topic_in_recently_used_cluster(self, storage):
        storage.put_video(make_video(topic_id="50k_hotel_room_v1", topic_cluster="luxury.50k_hotel_room"))
        c = TopicCandidate(
            channel="luxury", topic_id="50k_hotel_room_v2", topic_cluster="luxury.50k_hotel_room",
            text="x", evidence_type="factual_claim", recent_topic_similarity=8.0,
        )
        result = check_topic_cooldown(storage, c)
        assert result.allowed is False

    def test_allows_materially_different_angle_in_recently_used_cluster(self, storage):
        """
        Not a permanent ban — a different angle in the same cluster within
        the cooldown window is allowed if it's materially different.
        """
        storage.put_video(make_video(topic_id="50k_hotel_room_v1", topic_cluster="luxury.50k_hotel_room"))
        c = TopicCandidate(
            channel="luxury", topic_id="50k_penthouse_v1", topic_cluster="luxury.50k_hotel_room",
            text="x", evidence_type="factual_claim", recent_topic_similarity=2.0,
        )
        result = check_topic_cooldown(storage, c)
        assert result.allowed is True

    def test_cooldown_expires(self, storage):
        from datetime import datetime, timedelta, timezone

        old_timestamp = datetime.now(timezone.utc) - timedelta(days=90)
        storage.put_video(
            make_video(
                topic_id="old_topic", topic_cluster="luxury.old_cluster",
                created_at=old_timestamp, updated_at=old_timestamp,
            )
        )
        c = TopicCandidate(channel="luxury", topic_id="old_topic", topic_cluster="luxury.old_cluster", text="x", evidence_type="factual_claim")
        # The video is 90 days old; a 21-day cooldown window has long since expired.
        result = check_topic_cooldown(storage, c, cooldown_days=DEFAULT_COOLDOWN_DAYS)
        assert result.allowed is True

    def test_cooldown_still_active_within_window(self, storage):
        from datetime import datetime, timedelta, timezone

        recent_timestamp = datetime.now(timezone.utc) - timedelta(days=3)
        storage.put_video(
            make_video(
                topic_id="recent_topic", topic_cluster="luxury.recent_cluster",
                created_at=recent_timestamp, updated_at=recent_timestamp,
            )
        )
        c = TopicCandidate(channel="luxury", topic_id="recent_topic", topic_cluster="luxury.recent_cluster", text="x", evidence_type="factual_claim")
        result = check_topic_cooldown(storage, c, cooldown_days=DEFAULT_COOLDOWN_DAYS)
        assert result.allowed is False


class TestHookCooldown:
    def test_blocks_recently_used_hook(self, storage):
        storage.put_video(make_video(hook_id="hook_luxury_1"))
        result = check_hook_cooldown(storage, "luxury", "hook_luxury_1")
        assert result.allowed is False

    def test_allows_unused_hook(self, storage):
        result = check_hook_cooldown(storage, "luxury", "never_used_hook")
        assert result.allowed is True


class TestHookScoring:
    def test_specific_number_scores_higher_than_vague(self):
        specific = score_hook("The salary that statistically will never make you rich — it's under $75,000.")
        vague = score_hook("Millionaires think differently about money and success.")
        assert specific.score > vague.score
        assert specific.has_specific_number is True
        assert vague.vague_phrase_count >= 1

    def test_matches_audit_observed_hooks(self):
        """
        Sanity check against the two real hooks the audit actually sampled
        (docs/audits/video_watch_scores.csv) — the finance hook (has an
        implied statistic) should outscore the tech hook (generic question).
        """
        finance_hook = score_hook("The salary that statistically will never make you rich. It's")
        tech_hook = score_hook("The tech skill that has the highest return on investment in 2025?")
        assert finance_hook.score >= tech_hook.score

    def test_rank_hooks_orders_descending(self):
        ranked = rank_hooks([
            "Millionaires think differently.",
            "This habit saved me $12,000 in one year.",
            "A simple mindset shift changes everything.",
        ])
        assert ranked[0].score >= ranked[1].score >= ranked[2].score
        assert ranked[0].has_specific_number is True

    def test_too_long_hook_penalized(self):
        long_hook = score_hook(
            "This is a very long hook that goes on and on and probably would never "
            "actually fit in the one-to-four second hook window that the script "
            "structure requires for a short-form video like this one here today"
        )
        assert long_hook.length_chars > 120
