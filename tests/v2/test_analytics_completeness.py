"""
tests/v2/test_analytics_completeness.py
Tests for compute_analytics_completeness() and its supporting functions
(youtube/v2/analytics.py) against a real LocalFileStorageAdapter — Phase 7
of the integration/parity pass (docs/v2/ANALYTICS_COMPLETENESS.md).

Run: python -m pytest tests/v2/test_analytics_completeness.py -v
"""

import tempfile
from datetime import datetime, timedelta, timezone

import pytest
from v2.analytics import (
    STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD,
    analytics_completeness_report,
    check_for_completeness_gaps,
    compute_analytics_completeness,
    stage_a_blocked_by_analytics_gaps,
)
from v2.schema import DataState, PerformanceSnapshot, VideoRecord
from v2.storage import LocalFileStorageAdapter

NOW = datetime(2026, 7, 11, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


def make_video(**overrides):
    defaults = dict(
        channel="finance",
        title="Test video",
        format_id="fmt_1",
        topic_id="top_1",
        topic_cluster="saving",
        question="q",
        evidence_type="calculation",
        hook_id="hook_1",
        hook_type="stat_shock",
        prompt_version="v1",
        model_provider="openai",
        model_name="gpt-4o",
        voice_provider="gtts",
        duration_seconds=40.0,
        word_count=100,
        scene_count=4,
        upload_status="uploaded",
    )
    defaults.update(overrides)
    return VideoRecord(**defaults)


def make_snapshot(video_id, hours_since_publish, status=DataState.LIVE, **overrides):
    defaults = dict(
        video_id=video_id, hours_since_publish=hours_since_publish,
        source="studio_content", status=status, captured_at=NOW,
    )
    defaults.update(overrides)
    return PerformanceSnapshot(**defaults)


class TestComputeAnalyticsCompleteness:
    def test_no_expected_videos_returns_unavailable(self, storage):
        # compute_analytics_completeness() matches the mission's literal
        # signature (no `now` param) — tested via analytics_completeness_report()
        # here so the test can hold time fixed; test_compute_analytics_completeness_
        # returns_metric_value_directly below exercises the real entry point.
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.completeness.state == DataState.UNAVAILABLE
        assert report.completeness.value is None
        assert report.expected_count == 0

    def test_video_too_recent_is_not_yet_expected(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=2))
        storage.put_video(video)
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.expected_count == 0

    def test_video_old_enough_but_no_snapshot_is_a_gap(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=30))
        storage.put_video(video)
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.expected_count == 1
        assert report.captured_count == 0
        assert report.completeness.value == 0.0

    def test_video_with_matching_snapshot_within_tolerance_is_captured(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=25))
        storage.put_video(video)
        storage.put_performance_snapshot(make_snapshot(video.video_id, hours_since_publish=24.5))
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.expected_count == 1
        assert report.captured_count == 1
        assert report.completeness.value == 100.0
        assert report.completeness.state == DataState.LIVE

    def test_snapshot_outside_tolerance_window_does_not_count(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=25))
        storage.put_video(video)
        storage.put_performance_snapshot(
            make_snapshot(video.video_id, hours_since_publish=10.0)  # nowhere near 24h
        )
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.captured_count == 0

    def test_api_error_snapshot_does_not_count_as_captured(self, storage):
        """An attempt happened but produced no usable data — that's exactly
        the gap this exists to surface, so it must not count as captured."""
        video = make_video(publication_time=NOW - timedelta(hours=25))
        storage.put_video(video)
        storage.put_performance_snapshot(
            make_snapshot(video.video_id, hours_since_publish=24.0, status=DataState.API_ERROR)
        )
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.captured_count == 0

    def test_measured_zero_snapshot_counts_as_captured(self, storage):
        """A genuine zero is real data, not a gap."""
        video = make_video(publication_time=NOW - timedelta(hours=25))
        storage.put_video(video)
        storage.put_performance_snapshot(
            make_snapshot(video.video_id, hours_since_publish=24.0, status=DataState.MEASURED_ZERO)
        )
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.captured_count == 1

    def test_video_older_than_lookback_excluded_from_expected(self, storage):
        video = make_video(publication_time=NOW - timedelta(days=200))
        storage.put_video(video)
        report = analytics_completeness_report(
            storage, "finance", "24h", now=NOW, expected_lookback=timedelta(days=90),
        )
        assert report.expected_count == 0

    def test_partial_completeness_computed_correctly(self, storage):
        v1 = make_video(publication_time=NOW - timedelta(hours=30))
        v2 = make_video(publication_time=NOW - timedelta(hours=30))
        storage.put_video(v1)
        storage.put_video(v2)
        storage.put_performance_snapshot(make_snapshot(v1.video_id, hours_since_publish=24.0))
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.expected_count == 2
        assert report.captured_count == 1
        assert report.completeness.value == 50.0

    def test_draft_videos_excluded_from_expected(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=30), upload_status="draft")
        storage.put_video(video)
        report = analytics_completeness_report(storage, "finance", "24h", now=NOW)
        assert report.expected_count == 0

    def test_unknown_horizon_raises(self, storage):
        with pytest.raises(ValueError):
            analytics_completeness_report(storage, "finance", "9999h", now=NOW)

    def test_compute_analytics_completeness_returns_metric_value_directly(self, storage):
        video = make_video(publication_time=NOW - timedelta(hours=25))
        storage.put_video(video)
        storage.put_performance_snapshot(make_snapshot(video.video_id, hours_since_publish=24.5))
        result = compute_analytics_completeness(storage, "finance", "24h")
        assert result.value is not None
        assert result.state == DataState.LIVE


class TestCheckForCompletenessGaps:
    def test_no_alert_when_no_expected_videos(self, storage):
        alerts = check_for_completeness_gaps(storage, ["finance"], ["24h"])
        assert alerts == []

    def test_alert_fired_below_threshold(self, storage):
        for _ in range(4):
            video = make_video(publication_time=NOW - timedelta(hours=30))
            storage.put_video(video)
        # only capture 1 of 4 -> 25% completeness, well below 80% threshold
        first = storage.query_videos("finance")[0]
        storage.put_performance_snapshot(make_snapshot(first.video_id, hours_since_publish=24.0))

        # patch "now" isn't exposed on check_for_completeness_gaps directly;
        # use publication times relative to real now instead for this test.
        alerts = check_for_completeness_gaps(storage, ["finance"], ["24h"])
        assert len(alerts) == 1
        assert alerts[0]["type"] == "missing_channel_data"
        assert alerts[0]["channel"] == "finance"
        assert "24h" in alerts[0]["message"]

    def test_no_alert_when_above_threshold(self, storage):
        videos = [make_video(publication_time=datetime.now(timezone.utc) - timedelta(hours=30)) for _ in range(4)]
        for v in videos:
            storage.put_video(v)
        for v in videos:
            storage.put_performance_snapshot(make_snapshot(v.video_id, hours_since_publish=24.0))
        alerts = check_for_completeness_gaps(storage, ["finance"], ["24h"])
        assert alerts == []

    def test_severity_critical_when_far_below_threshold(self, storage):
        for _ in range(10):
            storage.put_video(make_video(publication_time=datetime.now(timezone.utc) - timedelta(hours=30)))
        alerts = check_for_completeness_gaps(storage, ["finance"], ["24h"])
        assert len(alerts) == 1
        assert alerts[0]["severity"] == "critical"


class TestStageABlockedByAnalyticsGaps:
    def test_not_blocked_when_no_data_yet(self, storage):
        assert stage_a_blocked_by_analytics_gaps(storage, ["finance"], ["24h"]) is False

    def test_blocked_when_completeness_below_threshold(self, storage):
        for _ in range(4):
            storage.put_video(make_video(publication_time=datetime.now(timezone.utc) - timedelta(hours=30)))
        assert stage_a_blocked_by_analytics_gaps(storage, ["finance"], ["24h"]) is True

    def test_not_blocked_when_fully_captured(self, storage):
        videos = [make_video(publication_time=datetime.now(timezone.utc) - timedelta(hours=30)) for _ in range(3)]
        for v in videos:
            storage.put_video(v)
        for v in videos:
            storage.put_performance_snapshot(make_snapshot(v.video_id, hours_since_publish=24.0))
        assert stage_a_blocked_by_analytics_gaps(storage, ["finance"], ["24h"]) is False


def test_threshold_constant_is_80_percent():
    assert STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD == 80.0
