"""
tests/test_pipeline_queue_integration.py
Confirms youtube/pipeline.py's run_pipeline() actually short-circuits into
the queue-consumption path when a pending v2 upload exists, falls back to
legacy generation when the queue is empty (unless the channel is in
V2_STRICT_CHANNELS),
and is duplicate-upload-safe via the Redis-backed idempotency check —
the core of the Finance publish-pacing mission (2026-08-29) and its
go-live audit follow-up.

Every generation step (script/voice/footage/video), every real network
call, and the real Redis-backed idempotency store are mocked — this test
proves the BRANCHING and safety behavior, not the generation pipeline
itself (which has no pre-existing test coverage to extend safely within
this bounded mission).

Run: python -m pytest tests/test_pipeline_queue_integration.py -v
"""

from unittest.mock import MagicMock, patch

import pipeline
from v2.idempotency import ReconciliationResult


def _entry(video_id="vid_1", channel="finance"):
    return {
        "video_id": video_id, "channel": channel, "topic_id": "calc_mortgage_amortization",
        "title_a": "A", "title_b": "B", "description": "d", "tags": ["x"],
        "release_tag": "v2-finance-upload-queue", "asset_name": f"{video_id}.mp4",
    }


class TestQueueShortCircuit:
    def test_pending_queue_entry_skips_generation_and_uploads(self):
        """A reachable idempotency store saying 'no prior attempt' must
        result in a real upload_video() call and none of the generation
        steps running."""
        entry = _entry()
        fake_storage = MagicMock()
        fake_reconciliation = ReconciliationResult(decision="proceed", reason="no prior attempt")

        with patch("pipeline._pick_title_arm", return_value="a"), \
             patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.download_queued_asset", return_value="/tmp/vid_1.mp4"), \
             patch("upload_queue.mark_uploaded") as mock_mark_uploaded, \
             patch("v2.storage.get_storage_adapter", return_value=fake_storage), \
             patch("v2.idempotency.should_attempt_upload", return_value=fake_reconciliation), \
             patch("v2.idempotency.begin_upload_attempt", return_value=MagicMock()) as mock_begin, \
             patch("v2.idempotency.complete_upload_attempt") as mock_complete, \
             patch.object(pipeline, "upload_video", return_value="yt_abc123") as mock_upload, \
             patch.object(pipeline, "upload_to_tiktok", return_value=True), \
             patch.object(pipeline, "upload_to_instagram", return_value=True), \
             patch.object(pipeline, "generate_script") as mock_script, \
             patch.object(pipeline, "generate_voice") as mock_voice, \
             patch.object(pipeline, "generate_video") as mock_video, \
             patch.object(pipeline, "fetch_footage") as mock_footage, \
             patch.object(pipeline, "_send_discord"), \
             patch.object(pipeline, "_cleanup_temp"), \
             patch.object(pipeline, "PIPELINE_LOG", MagicMock(open=MagicMock())), \
             patch.object(pipeline, "_register_pending_ab_test") as mock_register:
            pipeline.run_pipeline("finance")

        mock_script.assert_not_called()
        mock_voice.assert_not_called()
        mock_video.assert_not_called()
        mock_footage.assert_not_called()
        mock_begin.assert_called_once()  # in_progress persisted BEFORE the real call
        mock_upload.assert_called_once()
        assert mock_upload.call_args.kwargs["title"] == "A"  # title_a, since the title pick is patched to "a"
        assert mock_upload.call_args.kwargs["video_path"] == "/tmp/vid_1.mp4"
        mock_complete.assert_called_once()
        assert mock_complete.call_args.kwargs["succeeded"] is True
        mock_mark_uploaded.assert_called_once()
        mock_register.assert_called_once()

    def test_already_succeeded_upload_is_never_repeated(self):
        """The core go-live-audit fix: if Redis says this exact entry
        already succeeded (even though the git-tracked queue still shows
        'pending' — e.g. a commit-logs push failed after a real upload),
        upload_video() must NOT be called again."""
        entry = _entry()
        existing_intent = MagicMock(youtube_video_id="yt_already_live")
        fake_reconciliation = ReconciliationResult(
            decision="skip_already_succeeded", reason="already succeeded", existing_intent=existing_intent,
        )

        with patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.download_queued_asset") as mock_download, \
             patch("upload_queue.mark_uploaded") as mock_mark_uploaded, \
             patch("v2.storage.get_storage_adapter", return_value=MagicMock()), \
             patch("v2.idempotency.should_attempt_upload", return_value=fake_reconciliation), \
             patch.object(pipeline, "upload_video") as mock_upload, \
             patch.object(pipeline, "_send_discord"):
            pipeline.run_pipeline("finance")

        mock_download.assert_not_called()
        mock_upload.assert_not_called()
        mock_mark_uploaded.assert_called_once_with(entry, "yt_already_live")

    def test_in_progress_upload_is_held_not_retried(self):
        entry = _entry()
        fake_reconciliation = ReconciliationResult(decision="hold_in_progress", reason="still running")

        with patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.download_queued_asset") as mock_download, \
             patch("v2.storage.get_storage_adapter", return_value=MagicMock()), \
             patch("v2.idempotency.should_attempt_upload", return_value=fake_reconciliation), \
             patch.object(pipeline, "upload_video") as mock_upload, \
             patch.object(pipeline, "_send_discord"):
            pipeline.run_pipeline("finance")

        mock_download.assert_not_called()
        mock_upload.assert_not_called()

    def test_unreachable_idempotency_store_refuses_to_upload(self):
        """Cannot verify prior state -> must not risk a blind re-upload.
        Marked failed, not silently skipped and not silently uploaded."""
        from v2.storage import StorageError

        entry = _entry()
        with patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.mark_failed") as mock_mark_failed, \
             patch("v2.storage.get_storage_adapter", side_effect=StorageError("unreachable")), \
             patch.object(pipeline, "upload_video") as mock_upload, \
             patch.object(pipeline, "_send_discord"):
            pipeline.run_pipeline("finance")

        mock_upload.assert_not_called()
        mock_mark_failed.assert_called_once()

    def test_upload_success_survives_secondary_step_failures(self):
        """A successful upload must not be recorded as failed just
        because a downstream, non-essential step (A/B registration,
        pipeline_log write, etc.) throws afterward."""
        entry = _entry()
        fake_reconciliation = ReconciliationResult(decision="proceed", reason="no prior attempt")

        with patch("pipeline._pick_title_arm", return_value="a"), \
             patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.download_queued_asset", return_value="/tmp/vid_1.mp4"), \
             patch("upload_queue.mark_uploaded") as mock_mark_uploaded, \
             patch("upload_queue.mark_failed") as mock_mark_failed, \
             patch("v2.storage.get_storage_adapter", return_value=MagicMock()), \
             patch("v2.idempotency.should_attempt_upload", return_value=fake_reconciliation), \
             patch("v2.idempotency.begin_upload_attempt", return_value=MagicMock()), \
             patch("v2.idempotency.complete_upload_attempt") as mock_complete, \
             patch.object(pipeline, "upload_video", return_value="yt_abc123"), \
             patch.object(pipeline, "upload_to_tiktok", side_effect=RuntimeError("tiktok down")), \
             patch.object(pipeline, "upload_to_instagram", side_effect=RuntimeError("ig down")), \
             patch.object(pipeline, "_register_pending_ab_test", side_effect=RuntimeError("disk full")), \
             patch.object(pipeline, "_send_discord"), \
             patch.object(pipeline, "_cleanup_temp"), \
             patch.object(pipeline, "PIPELINE_LOG", MagicMock(open=MagicMock())):
            pipeline.run_pipeline("finance")

        # complete_upload_attempt was called with succeeded=True and never again with False.
        assert mock_complete.call_args.kwargs["succeeded"] is True
        mock_mark_failed.assert_not_called()
        mock_mark_uploaded.assert_called_once()

    def test_v2_managed_channel_with_empty_queue_falls_back_to_legacy_by_default(self, monkeypatch):
        """Default policy (2026-10-09): an exhausted queue must NOT stall
        the channel — it falls through to the legacy generator."""
        monkeypatch.delenv("V2_STRICT_CHANNELS", raising=False)
        with patch("upload_queue.pop_next_queued_video", return_value=None), \
             patch("upload_queue.channel_has_v2_queue_history", return_value=True), \
             patch.object(pipeline, "_load_channel_config", side_effect=FileNotFoundError("no channel config")), \
             patch.object(pipeline, "_send_discord"):
            try:
                pipeline.run_pipeline("finance")
                assert False, "expected FileNotFoundError to propagate from Step 1"
            except FileNotFoundError:
                pass

    def test_v2_managed_channel_in_strict_mode_does_not_fall_back_to_legacy(self, monkeypatch):
        """With the channel listed in V2_STRICT_CHANNELS, an empty queue
        exits cleanly without resurrecting the legacy generator."""
        monkeypatch.setenv("V2_STRICT_CHANNELS", "finance")
        with patch("upload_queue.pop_next_queued_video", return_value=None), \
             patch("upload_queue.channel_has_v2_queue_history", return_value=True), \
             patch.object(pipeline, "_load_channel_config") as mock_load_config, \
             patch.object(pipeline, "_send_discord"):
            pipeline.run_pipeline("finance")

        mock_load_config.assert_not_called()

    def test_channel_with_no_v2_history_still_falls_through_to_legacy(self):
        """tech/luxury have no v2 pipeline yet — their existing
        generate-fresh-content behavior must remain completely
        unaffected by this mission."""
        with patch("upload_queue.pop_next_queued_video", return_value=None), \
             patch("upload_queue.channel_has_v2_queue_history", return_value=False), \
             patch.object(pipeline, "_load_channel_config", side_effect=FileNotFoundError("no channel config")), \
             patch.object(pipeline, "_send_discord"):
            try:
                pipeline.run_pipeline("tech")
                assert False, "expected FileNotFoundError to propagate from Step 1"
            except FileNotFoundError:
                pass

    def test_queue_check_failure_is_non_fatal_and_falls_through(self):
        """A broken queue check must never block ordinary content
        generation — falls through exactly like a channel with no v2
        history."""
        with patch("upload_queue.pop_next_queued_video", side_effect=RuntimeError("queue read failed")), \
             patch.object(pipeline, "_load_channel_config", side_effect=FileNotFoundError("no channel config")), \
             patch.object(pipeline, "_send_discord"):
            try:
                pipeline.run_pipeline("tech")
                assert False, "expected FileNotFoundError to propagate from Step 1"
            except FileNotFoundError:
                pass
