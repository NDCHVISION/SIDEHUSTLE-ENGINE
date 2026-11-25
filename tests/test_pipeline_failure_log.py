"""A run that raises leaves a 'failed' row (or 'success' if the video already shipped)."""
import importlib
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))


def _import_pipeline():
    # Stub heavy optional libraries (Google client, moviepy) that this
    # logic never touches, so the test runs without them installed.
    for _ in range(20):
        try:
            return importlib.import_module("pipeline")
        except ModuleNotFoundError as exc:
            parts = (exc.name or "").split(".")
            if not parts[0]:
                break
            for i in range(1, len(parts) + 1):
                name = ".".join(parts[:i])
                if name not in sys.modules:
                    sys.modules[name] = MagicMock()
                    if i > 1:
                        setattr(sys.modules[".".join(parts[:i - 1])], parts[i - 1], sys.modules[name])
    pytest.skip("pipeline imports could not be stubbed")


pipeline = _import_pipeline()


def test_failed_row_records_step_and_error():
    row = pipeline.failure_row({"channel": "tech", "status": "started", "topic": "t"},
                               RuntimeError("Pexels 500"), "8b fetch footage")
    assert row["status"] == "failed" and row["failed_step"] == "8b fetch footage"
    assert "Pexels 500" in row["error"] and row["topic"] == "t"


def test_uploaded_run_is_logged_as_success_so_it_is_not_reposted():
    row = pipeline.failure_row({"status": "started", "youtube_video_id": "abc"}, ValueError("x"), None)
    assert row["status"] == "success" and row["error"].startswith("ValueError")


def test_nothing_written_when_success_row_exists_or_no_run():
    assert pipeline.failure_row({"status": "success"}, ValueError("x"), None) is None
    assert pipeline.failure_row(None, ValueError("x"), None) is None


def test_discord_error_message_sets_failed_step_and_log_appends(tmp_path, monkeypatch):
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    log = tmp_path / "pipeline_log.jsonl"
    monkeypatch.setattr(pipeline, "PIPELINE_LOG", log)
    monkeypatch.setattr(pipeline, "_ACTIVE_RUN", {"channel": "finance", "status": "started"})
    pipeline._send_discord("[finance] Step 9 FAILED (render video): boom", is_error=True)
    pipeline._log_failure(RuntimeError("boom"))
    row = json.loads(log.read_text().strip())
    assert row["status"] == "failed" and row["failed_step"] == "9 render video"
