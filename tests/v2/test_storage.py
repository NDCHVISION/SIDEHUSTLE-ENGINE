"""
tests/v2/test_storage.py
Storage adapter tests against LocalFileStorageAdapter — no live credentials
required, mirrors the interface RedisStorageAdapter also implements.

Run: python -m pytest tests/v2/test_storage.py -v
"""

import tempfile

import pytest
from v2.schema import AssetRecord, DataState, PerformanceSnapshot, SceneRecord, VideoRecord
from v2.storage import LocalFileStorageAdapter, get_storage_adapter, StorageError


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


def make_video(**overrides):
    defaults = dict(
        channel="tech",
        title="Watch This Tool Turn a PDF Into a Course",
        format_id="tech.watch_this_tool",
        topic_id="pdf_to_course",
        topic_cluster="tech.pdf_to_course",
        question="Can this tool actually turn a real PDF into a real course in one take?",
        evidence_type="demonstration",
        hook_id="hook_tech_1",
        hook_type="visible_transformation",
        prompt_version="v1",
        model_provider="openai",
        model_name="gpt-4o",
        voice_provider="gtts",
        duration_seconds=40.0,
        word_count=110,
        scene_count=5,
    )
    defaults.update(overrides)
    return VideoRecord(**defaults)


class TestVideoStorage:
    def test_put_and_get_round_trip(self, storage):
        v = make_video()
        storage.put_video(v)
        fetched = storage.get_video(v.video_id)
        assert fetched is not None
        assert fetched.title == v.title
        assert fetched.channel == "tech"

    def test_get_missing_video_returns_none(self, storage):
        assert storage.get_video("vid_does_not_exist") is None

    def test_query_videos_filters_by_channel(self, storage):
        storage.put_video(make_video(channel="tech"))
        storage.put_video(make_video(channel="finance", topic_id="other"))
        tech_only = storage.query_videos(channel="tech")
        assert len(tech_only) == 1
        assert tech_only[0].channel == "tech"

    def test_query_videos_dedupes_to_latest_write(self, storage):
        v = make_video()
        storage.put_video(v)
        v.upload_status = "uploaded"
        storage.put_video(v)  # append-only log — second write for same video_id
        results = storage.query_videos(channel="tech")
        assert len(results) == 1
        assert results[0].upload_status == "uploaded"


class TestAssetDuplicateDetection:
    def test_find_assets_by_hash_enables_exact_duplicate_check(self, storage):
        a1 = AssetRecord(
            source_provider="pexels", local_path_or_storage_key="temp/a.mp4",
            file_hash="samehash123", channel="luxury", visual_archetype="hotel_room_interior",
        )
        storage.put_asset(a1)
        matches = storage.find_assets_by_hash("samehash123")
        assert len(matches) == 1
        assert matches[0].asset_id == a1.asset_id

    def test_no_match_for_unseen_hash(self, storage):
        assert storage.find_assets_by_hash("never_seen") == []


class TestPerformanceHistory:
    def test_snapshots_accumulate_in_order(self, storage):
        video_id = "vid_perf_test"
        storage.put_performance_snapshot(
            PerformanceSnapshot(
                video_id=video_id, hours_since_publish=1.0, source="youtube_studio_content_table",
                status=DataState.LIVE, views=3, views_state=DataState.LIVE,
            )
        )
        storage.put_performance_snapshot(
            PerformanceSnapshot(
                video_id=video_id, hours_since_publish=24.0, source="youtube_studio_content_table",
                status=DataState.LIVE, views=12, views_state=DataState.LIVE,
            )
        )
        history = storage.get_performance_history(video_id)
        assert len(history) == 2
        assert history[0].hours_since_publish == 1.0
        assert history[1].views == 12

    def test_metric_value_fields_round_trip_through_storage(self, storage):
        """
        Integration proof (not just a unit test) that MetricValue survives
        the full serialize -> JSON -> deserialize -> reconstruct cycle
        through the actual storage adapter, not just in-memory.
        """
        from v2.schema import MetricValue

        video_id = "vid_metric_roundtrip"
        storage.put_performance_snapshot(
            PerformanceSnapshot(
                video_id=video_id, hours_since_publish=24.0, source="youtube_studio_analytics_tab",
                status=DataState.LIVE, views=50, views_state=DataState.LIVE,
                likes=MetricValue.live(7.0),
                comments=MetricValue.unavailable(),
                estimated_rewatch_rate=MetricValue.estimated(0.12, confidence=0.55),
            )
        )
        history = storage.get_performance_history(video_id)
        assert len(history) == 1
        snap = history[0]
        assert snap.likes.value == 7.0
        assert snap.likes.state == DataState.LIVE
        assert snap.comments.state == DataState.UNAVAILABLE
        assert snap.comments.value is None
        assert snap.estimated_rewatch_rate.confidence == 0.55

    def test_old_v1_snapshot_dict_deserializes_via_migration(self, storage):
        """
        A pre-hardening (schema_version=1) snapshot written directly to the
        local store must still come back as a valid PerformanceSnapshot —
        proving the migration path works through the real storage adapter,
        not just against a hand-built dict in test_schema_hardening.py.
        """
        import json

        video_id = "vid_legacy"
        legacy_row = {
            "video_id": video_id, "hours_since_publish": 6.0, "source": "legacy_source",
            "status": "live", "views": 20, "views_state": "live",
            "shown_in_feed": None, "shown_in_feed_state": "unavailable",
            "viewed_vs_swiped": None, "viewed_vs_swiped_state": "unavailable",
            "likes": 3, "comments": None, "shares": None, "subscribers_gained": None,
            "average_view_duration": None, "average_percentage_viewed": None,
            "completion_rate": None, "estimated_rewatch_rate": None,
            "traffic_sources": None, "captured_at": "2026-01-01T00:00:00+00:00",
            "schema_version": 1,
        }
        with storage._path("performance").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(legacy_row) + "\n")

        history = storage.get_performance_history(video_id)
        assert len(history) == 1
        assert history[0].likes.value == 3
        assert history[0].likes.state == DataState.LIVE
        assert history[0].schema_version == 2


class TestTopicCooldown:
    def test_get_recent_topics_scopes_to_channel_and_cluster(self, storage):
        storage.put_video(make_video(topic_cluster="tech.pdf_to_course"))
        storage.put_video(
            make_video(channel="tech", topic_id="other_topic", topic_cluster="tech.ai_tax_prep")
        )
        recent = storage.get_recent_topics("tech", "tech.pdf_to_course", within_days=30)
        assert "pdf_to_course" in recent
        assert "other_topic" not in recent


class TestSceneStorage:
    def test_scenes_scoped_to_video(self, storage):
        v = make_video()
        storage.put_video(v)
        storage.put_scene(
            SceneRecord(
                video_id=v.video_id, narration_start=0.0, narration_end=4.0, purpose="hook",
                visual_subject="cursor pasting a PDF", visual_action="drag and drop",
                media_type="screen_recording", expected_duration=4.0,
                transition_reason="tech identity requires real screen recording for the hook",
            )
        )
        scenes = storage.get_scenes_for_video(v.video_id)
        assert len(scenes) == 1
        assert scenes[0].media_type == "screen_recording"


class TestFactory:
    def test_unknown_backend_raises(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "carrier_pigeon")
        with pytest.raises(StorageError):
            get_storage_adapter()

    def test_redis_backend_raises_cleanly_without_credentials(self, monkeypatch):
        """
        Never silently falls back to local — that's the exact anti-pattern
        (silent degradation) this system exists to remove.
        """
        monkeypatch.setenv("STORAGE_BACKEND", "redis")
        monkeypatch.delenv("UPSTASH_REDIS_REST_URL", raising=False)
        monkeypatch.delenv("UPSTASH_REDIS_REST_TOKEN", raising=False)
        with pytest.raises(StorageError):
            get_storage_adapter()

    def test_local_backend_selectable(self, monkeypatch, tmp_path):
        monkeypatch.setenv("STORAGE_BACKEND", "local")
        monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path))
        adapter = get_storage_adapter()
        assert isinstance(adapter, LocalFileStorageAdapter)
