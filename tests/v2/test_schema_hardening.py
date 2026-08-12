"""
tests/v2/test_schema_hardening.py
Tests for the Phase 2 schema hardening: MetricValue, per-type schema
versioning/migration, and the new lineage fields on VideoRecord/AssetRecord.

Run: python -m pytest tests/v2/test_schema_hardening.py -v
"""

import pytest
from v2.schema import (
    AssetRecord,
    CURRENT_VERSIONS,
    DataState,
    MetricValue,
    PerformanceSnapshot,
    SchemaError,
    VideoRecord,
    migrate_record,
    now_utc,
)


class TestMetricValue:
    def test_live_value_requires_a_number(self):
        with pytest.raises(SchemaError):
            MetricValue(value=None, state=DataState.LIVE)

    def test_unavailable_must_not_carry_a_value(self):
        with pytest.raises(SchemaError):
            MetricValue(value=5.0, state=DataState.UNAVAILABLE)

    def test_confidence_only_valid_with_estimated_state(self):
        with pytest.raises(SchemaError):
            MetricValue(value=5.0, state=DataState.LIVE, confidence=0.8)

    def test_confidence_must_be_in_unit_interval(self):
        with pytest.raises(SchemaError):
            MetricValue(value=5.0, state=DataState.ESTIMATED, confidence=1.5)

    def test_valid_estimated_metric_with_confidence(self):
        m = MetricValue(value=5.0, state=DataState.ESTIMATED, confidence=0.7)
        assert m.confidence == 0.7

    def test_convenience_constructors(self):
        assert MetricValue.unavailable().state == DataState.UNAVAILABLE
        assert MetricValue.live(42.0).value == 42.0
        assert MetricValue.estimated(10.0, confidence=0.9).confidence == 0.9

    def test_measured_at_defaults_to_now(self):
        m = MetricValue.live(1.0)
        assert m.measured_at is not None

    def test_each_metric_can_have_independent_measured_at(self):
        """
        The direct fix for ARCHITECTURE_REVIEW.md finding #1's measured_at
        gap: two metrics on the same snapshot can now reflect genuinely
        different fetch times instead of one snapshot-level timestamp
        standing in for both.
        """
        early = now_utc()
        m1 = MetricValue(value=5.0, state=DataState.LIVE, measured_at=early)
        m2 = MetricValue.live(6.0)  # measured "now", later than early
        assert m1.measured_at <= m2.measured_at


class TestPerformanceSnapshotWithMetricValue:
    def test_all_eleven_metrics_can_now_carry_state(self):
        """
        Direct regression test for ARCHITECTURE_REVIEW.md finding #1:
        previously only views/shown_in_feed/viewed_vs_swiped had state
        tracking; the other 8 were bare untracked numbers.
        """
        snap = PerformanceSnapshot(
            video_id="vid_1", hours_since_publish=24.0, source="youtube_studio_analytics_tab",
            status=DataState.LIVE,
            views=100, views_state=DataState.LIVE,
            likes=MetricValue.live(5.0),
            comments=MetricValue.unavailable(),
            shares=MetricValue.live(2.0),
            subscribers_gained=MetricValue.live(1.0),
            average_view_duration=MetricValue.live(12.5),
            average_percentage_viewed=MetricValue.live(0.4),
            completion_rate=MetricValue.live(0.3),
            estimated_rewatch_rate=MetricValue.estimated(0.05, confidence=0.6),
        )
        assert snap.likes.state == DataState.LIVE
        assert snap.comments.state == DataState.UNAVAILABLE
        assert snap.comments.value is None
        assert snap.estimated_rewatch_rate.confidence == 0.6

    def test_unset_metric_fields_remain_none_not_forced_unavailable(self):
        """None still means 'not attempted for this snapshot' — distinct
        from a MetricValue explicitly carrying UNAVAILABLE."""
        snap = PerformanceSnapshot(
            video_id="vid_1", hours_since_publish=1.0, source="x", status=DataState.LIVE,
        )
        assert snap.likes is None


class TestVideoRecordLineage:
    def test_lineage_fields_default_to_none_or_generated(self):
        v = VideoRecord(
            channel="finance", title="t", format_id="f", topic_id="t1", topic_cluster="c",
            question="q", evidence_type="calculation", hook_id="h", hook_type="ht",
            prompt_version="v1", model_provider="openai", model_name="gpt-4o",
            voice_provider="gtts", duration_seconds=30, word_count=90, scene_count=3,
        )
        assert v.pipeline_run_id is None
        assert v.experiment_id is None
        assert v.generation_id.startswith("gen_")
        assert v.idempotency_key is None

    def test_lineage_fields_settable(self):
        v = VideoRecord(
            channel="tech", title="t", format_id="f", topic_id="t1", topic_cluster="c",
            question="q", evidence_type="demonstration", hook_id="h", hook_type="ht",
            prompt_version="v1", model_provider="openai", model_name="gpt-4o",
            voice_provider="gtts", duration_seconds=30, word_count=90, scene_count=3,
            pipeline_run_id="run_123", experiment_id="exp_456", content_fingerprint="abc123",
        )
        assert v.pipeline_run_id == "run_123"
        assert v.experiment_id == "exp_456"

    def test_schema_version_bumped_for_lineage_addition(self):
        assert CURRENT_VERSIONS["VideoRecord"] == 2


class TestAssetRecordLineage:
    def test_record_reuse_keeps_use_count_and_history_in_sync(self):
        """
        Direct fix for the previously-missing videos_used_in field — the
        original spec called for 'reuse history,' but only a bare
        use_count integer existed.
        """
        asset = AssetRecord(
            source_provider="pexels", local_path_or_storage_key="x.mp4",
            file_hash="abc", channel="luxury", visual_archetype="hotel_room_interior",
        )
        assert asset.use_count == 1
        assert asset.videos_used_in == []

        asset.record_reuse("vid_a")
        asset.record_reuse("vid_b")
        assert asset.videos_used_in == ["vid_a", "vid_b"]
        assert asset.use_count == 2  # never drifts from len(videos_used_in)

    def test_license_lineage_defaults_are_conservative(self):
        """Default license_status is 'unknown', not silently 'confirmed_free' —
        a real system should never assume commercial rights it hasn't verified."""
        asset = AssetRecord(
            source_provider="pexels", local_path_or_storage_key="x.mp4",
            file_hash="abc", channel="luxury", visual_archetype="hotel_room_interior",
        )
        assert asset.license_status == "unknown"
        assert asset.commercial_rights is False

    def test_cooldown_history_is_a_list_not_a_single_value(self):
        asset = AssetRecord(
            source_provider="pexels", local_path_or_storage_key="x.mp4",
            file_hash="abc", channel="luxury", visual_archetype="hotel_room_interior",
        )
        asset.cooldown_history.append({"started_at": "2026-01-01", "ended_at": "2026-01-15", "reason": "overused archetype"})
        assert len(asset.cooldown_history) == 1


class TestSchemaMigration:
    def test_video_v1_dict_migrates_to_v2(self):
        v1_data = {
            "channel": "finance", "title": "t", "format_id": "f", "topic_id": "t1",
            "topic_cluster": "c", "question": "q", "evidence_type": "calculation",
            "hook_id": "h", "hook_type": "ht", "prompt_version": "v1",
            "model_provider": "openai", "model_name": "gpt-4o", "voice_provider": "gtts",
            "duration_seconds": 30, "word_count": 90, "scene_count": 3,
            "video_id": "vid_old", "schema_version": 1,
        }
        migrated = migrate_record("VideoRecord", v1_data)
        assert migrated["schema_version"] == 2
        assert migrated["pipeline_run_id"] is None
        assert "generation_id" in migrated

    def test_already_current_version_is_a_no_op(self):
        data = {"schema_version": 2, "channel": "finance"}
        result = migrate_record("VideoRecord", data)
        assert result["schema_version"] == 2

    def test_missing_migration_step_raises_rather_than_silently_passing(self):
        with pytest.raises(SchemaError):
            migrate_record("VideoRecord", {"schema_version": 1}, target_version=99)

    def test_unknown_record_type_raises(self):
        with pytest.raises(SchemaError):
            migrate_record("NotARealRecordType", {})

    def test_snapshot_v1_bare_numbers_become_live_metric_values(self):
        v1_data = {
            "video_id": "vid_1", "hours_since_publish": 24.0, "source": "test",
            "status": "live", "schema_version": 1,
            "likes": 42, "comments": None, "shares": 5,
        }
        migrated = migrate_record("PerformanceSnapshot", v1_data)
        assert migrated["schema_version"] == 2
        assert migrated["likes"]["value"] == 42
        assert migrated["likes"]["state"] == "live"
        assert migrated["comments"] is None

    def test_asset_v1_dict_migrates_to_v2_with_reuse_history_empty(self):
        v1_data = {
            "source_provider": "pexels", "local_path_or_storage_key": "x.mp4",
            "file_hash": "abc", "channel": "luxury", "visual_archetype": "hotel_room_interior",
            "schema_version": 1,
        }
        # No target_version -> migrates all the way to CURRENT_VERSIONS
        # (v3 since the production-throughput fix, 2026-08-07 — footage
        # approval-pool fields). Explicitly pinning target_version=2 here
        # is what actually tests "v1 -> v2" in isolation; the default-
        # target behavior (all the way to current) is covered by
        # test_asset_v1_dict_migrates_all_the_way_to_current below.
        migrated = migrate_record("AssetRecord", v1_data, target_version=2)
        assert migrated["schema_version"] == 2
        assert migrated["videos_used_in"] == []
        assert migrated["license_status"] == "unknown"

    def test_asset_v1_dict_migrates_all_the_way_to_current(self):
        v1_data = {
            "source_provider": "pexels", "local_path_or_storage_key": "x.mp4",
            "file_hash": "abc", "channel": "luxury", "visual_archetype": "hotel_room_interior",
            "schema_version": 1,
        }
        migrated = migrate_record("AssetRecord", v1_data)
        assert migrated["schema_version"] == 3
        assert migrated["videos_used_in"] == []
        assert migrated["license_status"] == "unknown"
        assert migrated["roles"] == []
        assert migrated["approval_status"] == "machine_approved"

    def test_migration_is_idempotent_when_fields_already_present(self):
        """Running migration twice on already-migrated data must not corrupt it."""
        v1_data = {
            "channel": "finance", "schema_version": 1, "pipeline_run_id": "already_set",
        }
        once = migrate_record("VideoRecord", v1_data)
        twice = migrate_record("VideoRecord", dict(once))
        assert once["pipeline_run_id"] == "already_set"
        assert twice["pipeline_run_id"] == "already_set"
