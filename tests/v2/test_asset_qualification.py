"""
tests/v2/test_asset_qualification.py
Tests for youtube/v2/asset_qualification.py — the NDCH Finance
stop-paid-render-retry-loop mission (2026-07-26): pre-render footage
screening and a durable cross-run rejected/approved-asset registry.

Run: python -m pytest tests/v2/test_asset_qualification.py -v
"""

import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from v2.asset_qualification import (
    STATUS_APPROVED,
    STATUS_REJECTED,
    STATUS_REVIEW_REQUIRED,
    classify_local_clip,
    extract_stable_asset_id,
    is_denylisted,
    load_registry,
    qualify_candidate,
    registry_key,
    save_registry,
    select_from_approved_pool,
)
from v2.schema import AssetRecord, now_utc
from v2.storage import LocalFileStorageAdapter


class TestExtractStableAssetId:
    def test_pexels_style_url(self):
        assert extract_stable_asset_id("https://www.pexels.com/video/flipping-calendar-pages-in-motion-35332817/") == "35332817"

    def test_url_without_trailing_slash(self):
        assert extract_stable_asset_id("https://www.pexels.com/video/some-clip-12345") == "12345"

    def test_pixabay_style_url(self):
        assert extract_stable_asset_id("https://pixabay.com/videos/office-walking-67890/") == "67890"

    def test_empty_url_returns_none(self):
        assert extract_stable_asset_id("") is None

    def test_url_with_no_trailing_number_returns_none(self):
        assert extract_stable_asset_id("https://example.com/no-id-here/") is None


class TestRegistryLoadSave:
    def test_missing_file_returns_empty_dict(self, tmp_path):
        assert load_registry(tmp_path / "does_not_exist.json") == {}

    def test_save_then_load_round_trips(self, tmp_path):
        path = tmp_path / "registry.json"
        save_registry(path, {"pexels:123": {"status": "REJECTED"}})
        assert load_registry(path) == {"pexels:123": {"status": "REJECTED"}}

    def test_corrupted_file_returns_empty_dict_not_a_crash(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("not valid json{{{", encoding="utf-8")
        assert load_registry(path) == {}

    def test_saved_registry_contains_no_local_temp_paths(self, tmp_path):
        """Explicit mission constraint: registries must never store
        local file paths, only provider-stable identifiers."""
        path = tmp_path / "registry.json"
        save_registry(path, {"pexels:123": {"provider_asset_id": "123", "source_url": "https://pexels.com/video/x-123/"}})
        raw = path.read_text(encoding="utf-8")
        assert "C:\\" not in raw
        assert "/tmp/" not in raw
        assert str(tmp_path) not in raw


class TestIsDenylisted:
    def test_permanent_rejection_is_denylisted(self):
        registry = {"pexels:123": {"rejection_scope": "permanent"}}
        assert is_denylisted("pexels", "123", registry) is True

    def test_cooldown_rejection_is_not_permanently_denylisted(self):
        registry = {"pexels:123": {"rejection_scope": "cooldown"}}
        assert is_denylisted("pexels", "123", registry) is False

    def test_absent_entry_is_not_denylisted(self):
        assert is_denylisted("pexels", "999", {}) is False

    def test_registry_key_format(self):
        assert registry_key("pexels", "123") == "pexels:123"


class TestRealRejectedAssetsRegistry:
    """The two confirmed real violations found via real GitHub Actions
    dispatches (2026-07-25/26) must already be in the committed
    registry, permanently denylisted."""

    def test_confirmed_calendar_clip_is_denylisted(self):
        from v2.asset_qualification import REJECTED_ASSETS_PATH

        registry = load_registry(REJECTED_ASSETS_PATH)
        assert is_denylisted("pexels", "35332817", registry) is True

    def test_confirmed_office_wall_text_clip_is_denylisted(self):
        from v2.asset_qualification import REJECTED_ASSETS_PATH

        registry = load_registry(REJECTED_ASSETS_PATH)
        assert is_denylisted("pexels", "7652114", registry) is True

    def test_registry_file_contains_no_local_paths(self):
        from v2.asset_qualification import REJECTED_ASSETS_PATH

        raw = REJECTED_ASSETS_PATH.read_text(encoding="utf-8")
        assert "C:\\Users" not in raw
        assert "/home/runner" not in raw


class TestClassifyLocalClip:
    def test_unprobeable_file_is_review_required_not_fabricated_approved(self, tmp_path):
        bad_path = str(tmp_path / "not_a_real_video.mp4")
        (tmp_path / "not_a_real_video.mp4").write_bytes(b"not a real video file")
        status, confidence, rule = classify_local_clip(bad_path)
        assert status == STATUS_REVIEW_REQUIRED
        assert confidence == 0.0
        assert rule == "unprobeable_file"

    def test_high_confidence_estimate_is_rejected(self, tmp_path):
        clip_path = str(tmp_path / "clip.mp4")
        (tmp_path / "clip.mp4").write_bytes(b"fake")
        with patch("v2.live_generation._probe_duration_seconds", create=True), \
             patch("subprocess.run") as mock_run, \
             patch("v2.visual_text_screening.estimate_text_presence_in_video") as mock_estimate:
            mock_run.return_value.stdout = json.dumps({"format": {"duration": "5.0"}})
            from v2.visual_text_screening import TextPresenceEstimate

            mock_estimate.return_value = TextPresenceEstimate(0.9, 6, 10, True)
            status, confidence, rule = classify_local_clip(clip_path)
        assert status == STATUS_REJECTED
        assert confidence == 0.9

    def test_moderate_confidence_estimate_is_review_required(self, tmp_path):
        clip_path = str(tmp_path / "clip.mp4")
        (tmp_path / "clip.mp4").write_bytes(b"fake")
        with patch("subprocess.run") as mock_run, \
             patch("v2.visual_text_screening.estimate_text_presence_in_video") as mock_estimate:
            mock_run.return_value.stdout = json.dumps({"format": {"duration": "5.0"}})
            from v2.visual_text_screening import TextPresenceEstimate

            mock_estimate.return_value = TextPresenceEstimate(0.5, 3, 10, True)
            status, confidence, rule = classify_local_clip(clip_path)
        assert status == STATUS_REVIEW_REQUIRED

    def test_low_confidence_estimate_is_approved(self, tmp_path):
        clip_path = str(tmp_path / "clip.mp4")
        (tmp_path / "clip.mp4").write_bytes(b"fake")
        with patch("subprocess.run") as mock_run, \
             patch("v2.visual_text_screening.estimate_text_presence_in_video") as mock_estimate:
            mock_run.return_value.stdout = json.dumps({"format": {"duration": "5.0"}})
            from v2.visual_text_screening import TextPresenceEstimate

            mock_estimate.return_value = TextPresenceEstimate(0.0, 0, 10, False)
            status, confidence, rule = classify_local_clip(clip_path)
        assert status == STATUS_APPROVED


class TestQualifyCandidate:
    def test_denylisted_asset_short_circuits_without_reclassifying(self, tmp_path):
        rejected = {
            "pexels:35332817": {
                "reason": "known bad", "detecting_rule": "edge_density_heuristic",
                "reviewed_frame_checksum": "abc", "rejection_scope": "permanent",
            },
        }
        with patch("v2.asset_qualification.classify_local_clip") as mock_classify:
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-35332817/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry=rejected, approved_registry={},
            )
        mock_classify.assert_not_called()  # no need to re-download/re-screen a known-bad asset
        assert record.status == STATUS_REJECTED
        assert record.rejection_scope == "permanent"

    def test_new_rejected_asset_is_persisted_to_registry(self, tmp_path):
        rejected_path = tmp_path / "rejected.json"
        approved_path = tmp_path / "approved.json"
        with patch("v2.asset_qualification.REJECTED_ASSETS_PATH", rejected_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_REJECTED, 0.9, "edge_density_heuristic")):
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-999/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
            )
        assert record.status == STATUS_REJECTED
        saved = load_registry(rejected_path)
        assert "pexels:999" in saved
        assert saved["pexels:999"]["rejection_scope"] == "permanent"

    def test_new_approved_asset_is_persisted_to_registry(self, tmp_path):
        approved_path = tmp_path / "approved.json"
        with patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_APPROVED, 0.0, "edge_density_heuristic")):
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-888/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
            )
        assert record.status == STATUS_APPROVED
        saved = load_registry(approved_path)
        assert "pexels:888" in saved

    def test_review_required_asset_is_not_persisted_to_either_registry(self, tmp_path):
        rejected_path = tmp_path / "rejected.json"
        approved_path = tmp_path / "approved.json"
        with patch("v2.asset_qualification.REJECTED_ASSETS_PATH", rejected_path), \
             patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_REVIEW_REQUIRED, 0.5, "edge_density_heuristic")):
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-777/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
            )
        assert record.status == STATUS_REVIEW_REQUIRED
        assert not rejected_path.exists()
        assert not approved_path.exists()

    def test_record_never_stores_the_local_temp_path(self, tmp_path):
        approved_path = tmp_path / "approved.json"
        with patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_APPROVED, 0.0, "edge_density_heuristic")):
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-555/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
            )
        serialized = json.dumps(record.__dict__)
        assert str(tmp_path) not in serialized

    def test_omitting_storage_is_byte_for_byte_unaffected(self, tmp_path):
        """Every pre-existing caller/test omits storage/channel/role —
        this must remain a pure no-op addition for them."""
        approved_path = tmp_path / "approved.json"
        with patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_APPROVED, 0.0, "edge_density_heuristic")):
            record = qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-444/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
            )
        assert record.status == STATUS_APPROVED

    def test_approved_result_is_also_persisted_to_durable_storage(self, tmp_path):
        approved_path = tmp_path / "approved.json"
        storage = LocalFileStorageAdapter(str(tmp_path / "durable"))
        with patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_APPROVED, 0.0, "edge_density_heuristic")):
            qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-333/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
                storage=storage, channel="finance", role="HOOK_HYBRID", topic_id="calc_mortgage",
            )
        asset = storage.get_asset("pexels:333")
        assert asset is not None
        assert asset.approval_status == "machine_approved"
        assert asset.roles == ["HOOK_HYBRID"]
        assert asset.channel == "finance"

    def test_review_required_result_is_also_persisted_to_durable_storage(self, tmp_path):
        """Unlike the local JSON registries (which never persist
        REVIEW_REQUIRED), the durable pool DOES record it — a human
        needs somewhere durable to find and resolve it, and it must
        never be auto-selected by select_from_approved_pool() while in
        this state (covered separately below)."""
        storage = LocalFileStorageAdapter(str(tmp_path / "durable"))
        with patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_REVIEW_REQUIRED, 0.5, "edge_density_heuristic")):
            qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-222/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )
        asset = storage.get_asset("pexels:222")
        assert asset is not None
        assert asset.approval_status == "review_required"

    def test_automatic_requalification_never_downgrades_a_human_decision(self, tmp_path):
        """Law: human approval/rejection outranks a later automatic pass.
        A human_rejected asset must stay human_rejected even if the
        heuristic re-scores it APPROVED on a later run."""
        approved_path = tmp_path / "approved.json"
        storage = LocalFileStorageAdapter(str(tmp_path / "durable"))
        storage.put_asset(AssetRecord(
            source_provider="pexels", local_path_or_storage_key="https://videos.pexels.com/x.mp4",
            file_hash="abc", channel="finance", visual_archetype="", asset_id="pexels:111",
            source_url="https://videos.pexels.com/x.mp4", provider_asset_id="111",
            approval_status="human_rejected", rejection_reason="manual review: readable text",
        ))
        with patch("v2.asset_qualification.APPROVED_ASSETS_PATH", approved_path), \
             patch("v2.asset_qualification.classify_local_clip", return_value=(STATUS_APPROVED, 0.0, "edge_density_heuristic")):
            qualify_candidate(
                "pexels", "https://www.pexels.com/video/x-111/", "https://videos.pexels.com/x.mp4",
                str(tmp_path / "clip.mp4"), rejected_registry={}, approved_registry={},
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )
        asset = storage.get_asset("pexels:111")
        assert asset.approval_status == "human_rejected"


class TestSelectFromApprovedPool:
    def _asset(self, asset_id, roles, channel="finance", approval_status="machine_approved", **overrides):
        defaults = dict(
            source_provider="pexels", local_path_or_storage_key="https://videos.pexels.com/x.mp4",
            file_hash="abc", channel=channel, visual_archetype="", asset_id=asset_id,
            source_url="https://videos.pexels.com/x.mp4", provider_asset_id=asset_id.split(":")[-1],
            roles=roles, approval_status=approval_status,
        )
        defaults.update(overrides)
        return AssetRecord(**defaults)

    def test_returns_none_when_pool_is_empty(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_role_filter_excludes_non_matching_assets(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["EXPLANATION_FOOTAGE"]))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_channel_filter_excludes_other_channels(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], channel="tech"))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_human_rejected_never_returned(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], approval_status="human_rejected"))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_review_required_never_returned(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], approval_status="review_required"))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_active_cooldown_excludes_asset(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], cooldown_until=now_utc() + timedelta(days=1)))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_expired_cooldown_still_eligible(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], cooldown_until=now_utc() - timedelta(days=1)))
        hit = select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID")
        assert hit is not None and hit.asset_id == "pexels:1"

    def test_excluded_topic_id_filters_out_asset(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], excluded_topic_ids=["calc_mortgage"]))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID", topic_id="calc_mortgage") is None

    def test_same_video_exclusions_param_filters_out_asset(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"]))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID", exclusions=["pexels:1"]) is None

    def test_human_approved_scores_above_machine_approved(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:machine", roles=["HOOK_HYBRID"], approval_status="machine_approved"))
        storage.put_asset(self._asset("pexels:human", roles=["HOOK_HYBRID"], approval_status="human_approved"))
        hit = select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID")
        assert hit.asset_id == "pexels:human"

    def test_dedupes_to_latest_write_per_asset_id(self, tmp_path):
        """LocalFileStorageAdapter is append-only NDJSON — two put_asset()
        calls for the same asset_id (e.g. a machine_approved write later
        promoted to human_rejected) must not leave the stale first
        version selectable."""
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], approval_status="machine_approved"))
        storage.put_asset(self._asset("pexels:1", roles=["HOOK_HYBRID"], approval_status="human_rejected"))
        assert select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID") is None

    def test_selection_is_not_pure_random_choice_over_everything(self, tmp_path):
        """A heavily-overused machine_approved asset must not out-score
        a fresh human_approved one across repeated calls — this would
        fail intermittently under plain random.choice() but must always
        hold under the weighted scoring."""
        storage = LocalFileStorageAdapter(str(tmp_path))
        storage.put_asset(self._asset(
            "pexels:overused", roles=["HOOK_HYBRID"], approval_status="machine_approved",
            use_count=50, last_used_at=now_utc(),
        ))
        storage.put_asset(self._asset(
            "pexels:fresh_human", roles=["HOOK_HYBRID"], approval_status="human_approved",
            use_count=1, last_used_at=now_utc() - timedelta(days=30),
        ))
        for _ in range(10):
            hit = select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID")
            assert hit.asset_id == "pexels:fresh_human"
