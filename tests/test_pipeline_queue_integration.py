"""
tests/test_pipeline_queue_integration.py
Confirms youtube/pipeline.py's run_pipeline() actually short-circuits into
the queue-consumption path when a pending v2 upload exists, and falls
through to normal generation when it doesn't — the core of the Finance
publish-pacing mission (2026-08-29).

Every generation step (script/voice/footage/video) and every real network
call is mocked — this test proves the BRANCHING behavior, not the
generation pipeline itself (which has no pre-existing test coverage to
extend safely within this bounded mission).

Run: python -m pytest tests/test_pipeline_queue_integration.py -v
"""

from unittest.mock import MagicMock, patch

import pipeline


class TestQueueShortCircuit:
    def test_pending_queue_entry_skips_generation_entirely(self):
        """When a queue entry exists, none of the generation-step
        functions (script/voice/footage/video) may be called."""
        entry = {
            "video_id": "vid_1", "channel": "finance", "topic_id": "calc_mortgage_amortization",
            "title_a": "A", "title_b": "B", "description": "d", "tags": ["x"],
            "release_tag": "v2-finance-upload-queue", "asset_name": "vid_1.mp4",
        }
        with patch("pipeline.random.choice", return_value="a"), \
             patch("upload_queue.pop_next_queued_video", return_value=entry), \
             patch("upload_queue.download_queued_asset", return_value="/tmp/vid_1.mp4"), \
             patch("upload_queue.mark_uploaded") as mock_mark_uploaded, \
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
        mock_upload.assert_called_once()
        assert mock_upload.call_args.kwargs["title"] == "A"  # title_a, since random.choice patched to "a"
        assert mock_upload.call_args.kwargs["video_path"] == "/tmp/vid_1.mp4"
        mock_mark_uploaded.assert_called_once()
        mock_register.assert_called_once()

    def test_empty_queue_falls_through_to_normal_generation(self):
        """No queue entry -> run_pipeline() must reach its normal Step 1
        (load channel config) exactly as before this mission — proven by
        letting _load_channel_config raise and asserting THAT specific
        exception propagates, rather than the function returning silently
        (which would mean it wrongly thought a queue entry existed)."""
        with patch("upload_queue.pop_next_queued_video", return_value=None), \
             patch.object(pipeline, "_load_channel_config", side_effect=FileNotFoundError("no channel config")), \
             patch.object(pipeline, "_send_discord"):
            try:
                pipeline.run_pipeline("finance")
                assert False, "expected FileNotFoundError to propagate from Step 1"
            except FileNotFoundError:
                pass

    def test_queue_check_failure_is_non_fatal_and_falls_through(self):
        """A broken queue check must never block ordinary content
        generation — falls through exactly like an empty queue."""
        with patch("upload_queue.pop_next_queued_video", side_effect=RuntimeError("queue read failed")), \
             patch.object(pipeline, "_load_channel_config", side_effect=FileNotFoundError("no channel config")), \
             patch.object(pipeline, "_send_discord"):
            try:
                pipeline.run_pipeline("finance")
                assert False, "expected FileNotFoundError to propagate from Step 1"
            except FileNotFoundError:
                pass
