"""
tests/v2/test_idempotency.py
Idempotent upload system tests — real end-to-end lifecycle scenarios
against the actual LocalFileStorageAdapter, not just isolated units.

Run: python -m pytest tests/v2/test_idempotency.py -v
"""

import tempfile
from datetime import datetime, timedelta, timezone

import pytest
from v2.idempotency import (
    IN_PROGRESS_TIMEOUT,
    begin_upload_attempt,
    complete_upload_attempt,
    compute_content_fingerprint,
    compute_idempotency_key,
    should_attempt_upload,
)
from v2.storage import LocalFileStorageAdapter


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


class TestFingerprinting:
    def test_identical_content_produces_identical_fingerprint(self):
        fp1 = compute_content_fingerprint("script text", "scene summary")
        fp2 = compute_content_fingerprint("script text", "scene summary")
        assert fp1 == fp2

    def test_different_script_produces_different_fingerprint(self):
        fp1 = compute_content_fingerprint("script A", "scenes")
        fp2 = compute_content_fingerprint("script B", "scenes")
        assert fp1 != fp2

    def test_different_scenes_produces_different_fingerprint(self):
        fp1 = compute_content_fingerprint("script", "scenes A")
        fp2 = compute_content_fingerprint("script", "scenes B")
        assert fp1 != fp2

    def test_idempotency_key_stable_for_same_video_retry(self):
        """A retry of the SAME video_id with the SAME content must produce
        the SAME key — this is the entire point of idempotency."""
        fp = compute_content_fingerprint("script", "scenes")
        key1 = compute_idempotency_key("finance", "vid_123", fp)
        key2 = compute_idempotency_key("finance", "vid_123", fp)
        assert key1 == key2

    def test_different_videos_produce_different_keys_even_with_same_content(self):
        fp = compute_content_fingerprint("script", "scenes")
        key1 = compute_idempotency_key("finance", "vid_A", fp)
        key2 = compute_idempotency_key("finance", "vid_B", fp)
        assert key1 != key2


class TestFirstAttempt:
    def test_no_prior_intent_proceeds(self, storage):
        result = should_attempt_upload(storage, "key_never_seen")
        assert result.decision == "proceed"
        assert result.existing_intent is None


class TestFullLifecycleSuccess:
    def test_begin_then_complete_success_then_second_attempt_skips(self, storage):
        """
        The actual duplicate-upload-prevention proof: a real upload
        succeeds once; a second attempt with the identical idempotency key
        (e.g. a GitHub Actions retry after the workflow re-triggered) must
        be skipped, not re-uploaded.
        """
        key = "key_success_test"
        decision1 = should_attempt_upload(storage, key)
        assert decision1.decision == "proceed"

        intent = begin_upload_attempt(storage, "vid_1", key, "finance")
        assert intent.status == "in_progress"
        assert intent.attempt_count == 1

        complete_upload_attempt(storage, intent, succeeded=True, youtube_video_id="yt_abc123")

        # Second attempt, same key — this is the real scenario a workflow
        # retry or a duplicated GitHub Actions run would produce.
        decision2 = should_attempt_upload(storage, key)
        assert decision2.decision == "skip_already_succeeded"
        assert decision2.existing_intent.youtube_video_id == "yt_abc123"


class TestFailureAndRetry:
    def test_failed_attempt_allows_retry_with_incremented_count(self, storage):
        key = "key_failure_test"
        intent = begin_upload_attempt(storage, "vid_2", key, "tech")
        complete_upload_attempt(storage, intent, succeeded=False, error="Connection reset")

        decision = should_attempt_upload(storage, key)
        assert decision.decision == "proceed"
        assert "failed" in decision.reason.lower()

        retry_intent = begin_upload_attempt(storage, "vid_2", key, "tech", prior_intent=decision.existing_intent)
        assert retry_intent.attempt_count == 2

    def test_retry_that_succeeds_then_blocks_further_attempts(self, storage):
        key = "key_retry_success"
        intent1 = begin_upload_attempt(storage, "vid_3", key, "luxury")
        complete_upload_attempt(storage, intent1, succeeded=False, error="timeout")

        decision = should_attempt_upload(storage, key)
        intent2 = begin_upload_attempt(storage, "vid_3", key, "luxury", prior_intent=decision.existing_intent)
        complete_upload_attempt(storage, intent2, succeeded=True, youtube_video_id="yt_xyz")

        final_decision = should_attempt_upload(storage, key)
        assert final_decision.decision == "skip_already_succeeded"


class TestInProgressHold:
    def test_fresh_in_progress_attempt_holds_new_attempts(self, storage):
        """
        Prevents a genuine concurrent-duplicate: if attempt A is still
        running (e.g. mid-upload), a second call for the same content
        should not race ahead and upload again.
        """
        key = "key_in_progress_test"
        begin_upload_attempt(storage, "vid_4", key, "finance")

        decision = should_attempt_upload(storage, key)
        assert decision.decision == "hold_in_progress"

    def test_stale_in_progress_attempt_allows_crash_recovery(self, storage):
        """
        Direct proof of crash-recovery: an attempt that started long
        enough ago that it can no longer plausibly still be running
        (the process almost certainly crashed) is allowed to retry.
        """
        key = "key_crashed_test"
        intent = begin_upload_attempt(storage, "vid_5", key, "tech")
        # Simulate a crash: manually backdate started_at past the timeout.
        intent.started_at = datetime.now(timezone.utc) - IN_PROGRESS_TIMEOUT - timedelta(minutes=5)
        storage.put_upload_intent(intent)

        decision = should_attempt_upload(storage, key)
        assert decision.decision == "proceed"
        assert "crashed" in decision.reason.lower() or "exceeded" in decision.reason.lower()

    def test_explicit_now_parameter_is_respected(self, storage):
        """Deterministic time-based test — no reliance on real wall-clock sleep."""
        key = "key_explicit_now"
        intent = begin_upload_attempt(storage, "vid_6", key, "finance")

        just_after = intent.started_at + timedelta(minutes=1)
        long_after = intent.started_at + IN_PROGRESS_TIMEOUT + timedelta(minutes=1)

        assert should_attempt_upload(storage, key, now=just_after).decision == "hold_in_progress"
        assert should_attempt_upload(storage, key, now=long_after).decision == "proceed"


class TestStoragePersistence:
    def test_upload_intent_round_trips_through_storage(self, storage):
        """Integration proof through the real adapter, not an in-memory object."""
        key = "key_persistence_test"
        intent = begin_upload_attempt(storage, "vid_7", key, "luxury")
        complete_upload_attempt(storage, intent, succeeded=True, youtube_video_id="yt_persisted")

        fetched = storage.get_upload_intent_by_key(key)
        assert fetched is not None
        assert fetched.status == "succeeded"
        assert fetched.youtube_video_id == "yt_persisted"
        assert fetched.video_id == "vid_7"
