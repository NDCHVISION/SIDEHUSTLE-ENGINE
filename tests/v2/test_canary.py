"""
tests/v2/test_canary.py
Tests for youtube/v2/canary.py — Phase 11, the only code path allowed to
call the real YouTube upload API. upload_fn is always a fake here: no
network calls, no google-api-python-client dependency required for this
suite (mirrors how test_live_generation.py fakes script/voice/render).

Run: python -m pytest tests/v2/test_canary.py -v
"""

import tempfile

import pytest
from v2.canary import CanaryUploadRequest, run_canary_upload
from v2.schema import VideoRecord
from v2.storage import LocalFileStorageAdapter


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


@pytest.fixture(autouse=True)
def canary_mode_off_by_default(monkeypatch):
    """Every test gets a clean slate; tests that need it on set it explicitly."""
    monkeypatch.delenv("CANARY_MODE", raising=False)


def make_video(**overrides):
    defaults = dict(
        channel="finance", title="A real approved title", format_id="fmt_1",
        topic_id="top_1", topic_cluster="cluster_1", question="q",
        evidence_type="calculation", hook_id="hook_1", hook_type="live_generation",
        prompt_version="v2.0", model_provider="openai", model_name="gpt-4o",
        voice_provider="gtts", duration_seconds=32.0, word_count=100, scene_count=3,
        monetization_mode="growth_priority", upload_status="approved",
    )
    defaults.update(overrides)
    return VideoRecord(**defaults)


def make_request(**overrides):
    defaults = dict(
        video=make_video(), video_path="/fake/path/video.mp4",
        description="A real generated description.", tags=["finance", "money"],
        script_text="This is the real narration script.", scene_summary="hook:motion_graphic|proof:motion_graphic",
        human_approved=True, human_approved_by="reviewer@ndchvision.com",
    )
    defaults.update(overrides)
    return CanaryUploadRequest(**defaults)


class FakeUploader:
    def __init__(self, video_id="yt_fake_123", should_fail=False):
        self.calls = []
        self.video_id = video_id
        self.should_fail = should_fail

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.should_fail:
            raise RuntimeError("simulated YouTube API failure")
        return self.video_id


class TestCanaryModeGate:
    def test_blocked_when_canary_mode_disabled(self, storage):
        uploader = FakeUploader()
        result = run_canary_upload(storage, make_request(), upload_fn=uploader)
        assert result.decision == "blocked"
        assert "CANARY_MODE" in result.reason
        assert len(uploader.calls) == 0

    def test_proceeds_when_canary_mode_enabled(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        result = run_canary_upload(storage, make_request(), upload_fn=uploader)
        assert result.decision == "uploaded"
        assert len(uploader.calls) == 1


class TestHumanApprovalGate:
    def test_blocked_without_human_approved_flag(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        result = run_canary_upload(storage, make_request(human_approved=False), upload_fn=uploader)
        assert result.decision == "blocked"
        assert "approval" in result.reason.lower()
        assert len(uploader.calls) == 0

    def test_blocked_with_empty_approver_name(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        result = run_canary_upload(storage, make_request(human_approved=True, human_approved_by="   "), upload_fn=uploader)
        assert result.decision == "blocked"
        assert len(uploader.calls) == 0

    def test_proceeds_with_recorded_approval(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        result = run_canary_upload(storage, make_request(), upload_fn=uploader)
        assert result.decision == "uploaded"


class TestUploadIsAlwaysUnlisted:
    def test_privacy_status_is_always_unlisted(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        run_canary_upload(storage, make_request(), upload_fn=uploader)
        assert uploader.calls[0]["privacy_status"] == "unlisted"


class TestAffiliateStripping:
    def test_affiliate_url_stripped_from_description_before_upload(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        request = make_request(description="Check this out: https://example.com/join?ref=TESTCODE")
        run_canary_upload(storage, request, upload_fn=uploader)
        assert "https://example.com" not in uploader.calls[0]["description"]

    def test_affiliate_tags_stripped(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        request = make_request(tags=["finance", "affiliate-partner", "referral-code"])
        run_canary_upload(storage, request, upload_fn=uploader)
        assert "affiliate-partner" not in uploader.calls[0]["tags"]
        assert "referral-code" not in uploader.calls[0]["tags"]


class TestIdempotency:
    def test_second_identical_request_skips_instead_of_reuploading(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader(video_id="yt_first_upload")
        request = make_request()

        first = run_canary_upload(storage, request, upload_fn=uploader)
        second = run_canary_upload(storage, request, upload_fn=uploader)

        assert first.decision == "uploaded"
        assert second.decision == "skipped_already_succeeded"
        assert second.youtube_video_id == "yt_first_upload"
        assert len(uploader.calls) == 1  # never called twice for the same content

    def test_different_video_id_is_a_separate_upload(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        first = run_canary_upload(storage, make_request(video=make_video()), upload_fn=uploader)
        second = run_canary_upload(storage, make_request(video=make_video()), upload_fn=uploader)
        assert first.decision == "uploaded"
        assert second.decision == "uploaded"
        assert len(uploader.calls) == 2


class TestUploadFailureHandling:
    def test_failed_upload_does_not_mark_video_uploaded(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader(should_fail=True)
        request = make_request()
        result = run_canary_upload(storage, request, upload_fn=uploader)
        assert result.decision == "blocked"
        assert request.video.upload_status != "uploaded"

    def test_retry_after_failure_can_proceed(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        failing_uploader = FakeUploader(should_fail=True)
        request = make_request()
        run_canary_upload(storage, request, upload_fn=failing_uploader)

        succeeding_uploader = FakeUploader(video_id="yt_retry_success")
        result = run_canary_upload(storage, request, upload_fn=succeeding_uploader)
        assert result.decision == "uploaded"
        assert result.youtube_video_id == "yt_retry_success"


class TestHonestAnalyticsAfterUpload:
    def test_analytics_status_is_unavailable_not_assumed(self, storage, monkeypatch):
        from v2.schema import DataState
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader()
        request = make_request()
        run_canary_upload(storage, request, upload_fn=uploader)
        assert request.video.analytics_status == DataState.UNAVAILABLE

    def test_video_persisted_with_youtube_video_id(self, storage, monkeypatch):
        monkeypatch.setenv("CANARY_MODE", "true")
        uploader = FakeUploader(video_id="yt_persisted_check")
        request = make_request()
        run_canary_upload(storage, request, upload_fn=uploader)
        fetched = storage.get_video(request.video.video_id)
        assert fetched.youtube_video_id == "yt_persisted_check"
        assert fetched.upload_status == "uploaded"
