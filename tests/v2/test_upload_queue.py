"""
tests/v2/test_upload_queue.py
Tests for youtube/v2/upload_queue.py — Finance publish-pacing mission
(2026-08-29): lets the existing daily_upload.yml cron consume one
pre-rendered v2 video per day instead of always generating fresh content.

All `gh` CLI calls are mocked — no real network, no real GitHub Release
access required to run this suite.

Run: python -m pytest tests/v2/test_upload_queue.py -v
"""

import json
from unittest.mock import patch

import pytest
from v2.upload_queue import (
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_UPLOADED,
    channel_has_v2_queue_history,
    download_queued_asset,
    load_queue,
    mark_failed,
    mark_uploaded,
    pop_next_queued_video,
    save_queue,
)


def _entry(video_id="vid_1", channel="finance", status=STATUS_PENDING, **overrides):
    e = {
        "video_id": video_id, "channel": channel, "topic_id": "calc_mortgage_amortization",
        "title_a": "A", "title_b": "B", "description": "d", "tags": ["x"],
        "release_tag": "v2-finance-upload-queue", "asset_name": f"{video_id}.mp4",
        "status": status, "youtube_video_id": None, "uploaded_at": None,
    }
    e.update(overrides)
    return e


class TestLoadSaveQueue:
    def test_missing_file_returns_empty_list(self, tmp_path):
        assert load_queue(tmp_path / "does_not_exist.json") == []

    def test_save_then_load_round_trips(self, tmp_path):
        path = tmp_path / "queue.json"
        queue = [_entry()]
        save_queue(queue, path)
        assert load_queue(path) == queue

    def test_corrupted_file_returns_empty_list_not_a_crash(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("not valid json{{{", encoding="utf-8")
        assert load_queue(path) == []


class TestPopNextQueuedVideo:
    def test_returns_first_pending_entry_for_channel(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1"), _entry("vid_2")], path)
        popped = pop_next_queued_video("finance", path)
        assert popped["video_id"] == "vid_1"

    def test_skips_already_uploaded_entries(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", status=STATUS_UPLOADED), _entry("vid_2")], path)
        popped = pop_next_queued_video("finance", path)
        assert popped["video_id"] == "vid_2"

    def test_skips_failed_entries(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", status=STATUS_FAILED), _entry("vid_2")], path)
        popped = pop_next_queued_video("finance", path)
        assert popped["video_id"] == "vid_2"

    def test_ignores_entries_for_other_channels(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", channel="tech")], path)
        assert pop_next_queued_video("finance", path) is None

    def test_returns_none_when_queue_empty(self, tmp_path):
        assert pop_next_queued_video("finance", tmp_path / "queue.json") is None

    def test_returns_none_when_all_entries_consumed(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", status=STATUS_UPLOADED), _entry("vid_2", status=STATUS_FAILED)], path)
        assert pop_next_queued_video("finance", path) is None

    def test_does_not_mutate_the_file(self, tmp_path):
        path = tmp_path / "queue.json"
        original = [_entry("vid_1"), _entry("vid_2")]
        save_queue(original, path)
        pop_next_queued_video("finance", path)
        assert load_queue(path) == original


class TestMarkUploaded:
    def test_sets_status_and_video_id(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1")], path)
        mark_uploaded(_entry("vid_1"), "yt_abc123", path)
        updated = load_queue(path)[0]
        assert updated["status"] == STATUS_UPLOADED
        assert updated["youtube_video_id"] == "yt_abc123"
        assert updated["uploaded_at"] is not None

    def test_only_touches_the_matching_entry(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1"), _entry("vid_2")], path)
        mark_uploaded(_entry("vid_1"), "yt_abc123", path)
        queue = load_queue(path)
        assert queue[0]["status"] == STATUS_UPLOADED
        assert queue[1]["status"] == STATUS_PENDING


class TestMarkFailed:
    def test_sets_status_failed_not_pending(self, tmp_path):
        """A failed entry must not stay STATUS_PENDING — otherwise every
        subsequent daily run would keep retrying the same broken entry
        forever instead of falling through to fresh-content generation."""
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1")], path)
        mark_failed(_entry("vid_1"), "download failed", path)
        updated = load_queue(path)[0]
        assert updated["status"] == STATUS_FAILED
        assert updated["error"] == "download failed"

    def test_failed_entry_is_skipped_by_pop_next(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1"), _entry("vid_2")], path)
        mark_failed(_entry("vid_1"), "boom", path)
        popped = pop_next_queued_video("finance", path)
        assert popped["video_id"] == "vid_2"


class TestChannelHasV2QueueHistory:
    def test_true_when_channel_has_any_entry_regardless_of_status(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", status=STATUS_UPLOADED)], path)
        assert channel_has_v2_queue_history("finance", path) is True

    def test_false_for_a_channel_that_has_never_had_an_entry(self, tmp_path):
        path = tmp_path / "queue.json"
        save_queue([_entry("vid_1", channel="finance")], path)
        assert channel_has_v2_queue_history("tech", path) is False

    def test_false_when_queue_file_does_not_exist(self, tmp_path):
        assert channel_has_v2_queue_history("finance", tmp_path / "does_not_exist.json") is False


class TestDownloadQueuedAsset:
    def test_calls_gh_release_download_with_correct_args(self, tmp_path):
        entry = _entry("vid_1")
        dest_dir = tmp_path / "download"

        def _fake_run(cmd, check):
            # Simulate `gh` actually placing the file.
            (dest_dir).mkdir(parents=True, exist_ok=True)
            (dest_dir / entry["asset_name"]).write_bytes(b"fake video bytes")

        with patch("v2.upload_queue.subprocess.run", side_effect=_fake_run) as mock_run:
            result = download_queued_asset(entry, dest_dir)

        args = mock_run.call_args[0][0]
        assert args[:4] == ["gh", "release", "download", entry["release_tag"]]
        assert "--pattern" in args and entry["asset_name"] in args
        assert result == str(dest_dir / entry["asset_name"])

    def test_raises_if_gh_reports_success_but_file_is_missing(self, tmp_path):
        entry = _entry("vid_1")
        with patch("v2.upload_queue.subprocess.run"):
            with pytest.raises(RuntimeError):
                download_queued_asset(entry, tmp_path / "download")
