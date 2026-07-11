"""
tests/v2/test_schema.py
Schema and data-state consistency tests for youtube/v2/schema.py.

Run: python -m pytest tests/v2/test_schema.py -v
"""

import pytest
from v2.schema import (
    AssetRecord,
    DataState,
    ExperimentRecord,
    PerformanceSnapshot,
    SceneRecord,
    SchemaError,
    VideoRecord,
)


def make_video(**overrides):
    defaults = dict(
        channel="finance",
        title="The Math Behind Compound Interest",
        format_id="finance.math_behind",
        topic_id="compound_interest_20yr",
        topic_cluster="finance.compound_interest",
        question="How much does starting 10 years earlier actually change your retirement balance?",
        evidence_type="calculation",
        hook_id="hook_001",
        hook_type="specific_number",
        prompt_version="v1",
        model_provider="openai",
        model_name="gpt-4o",
        voice_provider="gtts",
        duration_seconds=32.0,
        word_count=95,
        scene_count=4,
    )
    defaults.update(overrides)
    return VideoRecord(**defaults)


class TestVideoRecord:
    def test_creates_with_defaults(self):
        v = make_video()
        assert v.video_id.startswith("vid_")
        assert v.upload_status == "draft"
        assert v.analytics_status == DataState.UNAVAILABLE

    def test_to_dict_is_json_safe(self):
        import json

        v = make_video()
        d = v.to_dict()
        json.dumps(d)  # must not raise
        assert d["analytics_status"] == "unavailable"
        assert isinstance(d["created_at"], str)

    def test_channel_is_constrained_at_type_level(self):
        # Literal isn't enforced at runtime by dataclasses, but document the
        # intended contract so a future Pydantic upgrade has a test to satisfy.
        v = make_video(channel="finance")
        assert v.channel in ("finance", "tech", "luxury")


class TestPerformanceSnapshotDataStates:
    """
    These are the tests that directly encode 'never treat an API failure as
    zero views' (guardrail #9) and 'never represent estimated/placeholder/
    stale/unavailable data as live' (guardrail #8) as executable checks.
    """

    def test_live_value_requires_a_number(self):
        with pytest.raises(SchemaError):
            PerformanceSnapshot(
                video_id="vid_test",
                hours_since_publish=24.0,
                source="youtube_studio_content_table",
                status=DataState.LIVE,
                views=None,
                views_state=DataState.LIVE,
            )

    def test_measured_zero_requires_value_exactly_zero(self):
        with pytest.raises(SchemaError):
            PerformanceSnapshot(
                video_id="vid_test",
                hours_since_publish=24.0,
                source="youtube_studio_content_table",
                status=DataState.LIVE,
                views=5,
                views_state=DataState.MEASURED_ZERO,
            )

    def test_measured_zero_with_zero_value_is_valid(self):
        snap = PerformanceSnapshot(
            video_id="vid_test",
            hours_since_publish=24.0,
            source="youtube_studio_content_table",
            status=DataState.LIVE,
            views=0,
            views_state=DataState.MEASURED_ZERO,
        )
        assert snap.views == 0

    def test_api_error_must_not_carry_a_value(self):
        """
        This is the exact bug this schema exists to make impossible:
        youtube/ab_test.py's _get_video_views() returning 0 on API failure.
        """
        with pytest.raises(SchemaError):
            PerformanceSnapshot(
                video_id="vid_test",
                hours_since_publish=24.0,
                source="youtube_data_api",
                status=DataState.API_ERROR,
                views=0,
                views_state=DataState.API_ERROR,
            )

    def test_api_error_with_no_value_is_valid(self):
        snap = PerformanceSnapshot(
            video_id="vid_test",
            hours_since_publish=24.0,
            source="youtube_data_api",
            status=DataState.API_ERROR,
            views=None,
            views_state=DataState.API_ERROR,
        )
        assert snap.views is None
        assert snap.views_state == DataState.API_ERROR

    def test_unavailable_state_is_distinguishable_from_zero(self):
        unavailable = PerformanceSnapshot(
            video_id="vid_a", hours_since_publish=1.0, source="youtube_studio_content_table",
            status=DataState.UNAVAILABLE, views=None, views_state=DataState.UNAVAILABLE,
        )
        zero = PerformanceSnapshot(
            video_id="vid_b", hours_since_publish=1.0, source="youtube_studio_content_table",
            status=DataState.LIVE, views=0, views_state=DataState.MEASURED_ZERO,
        )
        assert unavailable.views != zero.views or unavailable.views_state != zero.views_state
        assert unavailable.views is None
        assert zero.views == 0


class TestAssetRecord:
    def test_creates_and_serializes(self):
        a = AssetRecord(
            source_provider="pexels",
            local_path_or_storage_key="temp/footage/clip_001.mp4",
            file_hash="deadbeef" * 8,
            channel="luxury",
            visual_archetype="hotel_room_interior",
        )
        d = a.to_dict()
        assert d["source_provider"] == "pexels"
        assert d["use_count"] == 1


class TestExperimentRecord:
    def test_rejects_multi_variable_experiments(self):
        with pytest.raises(SchemaError):
            ExperimentRecord(
                channel="tech",
                hypothesis="Screen recordings outperform stock footage",
                control_format="tech.watch_this_tool",
                treatment_format="tech.before_vs_after",
                changed_variable="media_type, duration",  # two variables — must be rejected
                success_metrics=["average_percentage_viewed"],
                minimum_sample=10,
            )

    def test_accepts_single_variable(self):
        exp = ExperimentRecord(
            channel="tech",
            hypothesis="Screen recordings outperform stock footage",
            control_format="tech.watch_this_tool",
            treatment_format="tech.watch_this_tool",
            changed_variable="media_type",
            success_metrics=["average_percentage_viewed"],
            minimum_sample=10,
        )
        assert exp.result == "pending"


class TestSceneRecord:
    def test_creates_with_media_type(self):
        s = SceneRecord(
            video_id="vid_test",
            narration_start=0.0,
            narration_end=4.0,
            purpose="hook",
            visual_subject="running total counter",
            visual_action="numbers increment from $0 to $50,000",
            media_type="motion_graphic",
            expected_duration=4.0,
            transition_reason="hook needs an immediate visual premise per script structure",
        )
        assert s.media_type == "motion_graphic"
        assert s.scene_id.startswith("scn_")
