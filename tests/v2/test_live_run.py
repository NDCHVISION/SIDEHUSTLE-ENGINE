"""
tests/v2/test_live_run.py
Tests for youtube/v2/live_run.py, the Phase 9 CLI entry point. Monkeypatches
generate_live_video so no real provider/network/render calls happen.

Run: python -m pytest tests/v2/test_live_run.py -v
"""

import json
import sys
from pathlib import Path

import pytest
import v2.live_run as live_run_module
from v2.live_generation import CostBreakdown, LiveGenerationResult
from v2.providers import GenerationLog
from v2.quality_gate import QualityGateResult
from v2.schema import VideoRecord


def make_fake_result(channel, topic_id, passed=True, blocked_reason=None):
    video = VideoRecord(
        channel=channel, title=f"Title for {topic_id}", format_id="fmt_1",
        topic_id=topic_id, topic_cluster="cluster_1", question="q",
        evidence_type="calculation" if channel == "finance" else ("demonstration" if channel == "tech" else "factual_claim"),
        hook_id=topic_id, hook_type="live_generation", prompt_version="v2.0",
        model_provider="openai", model_name="gpt-4o", voice_provider="gtts",
        duration_seconds=32.0, word_count=100, scene_count=3,
        monetization_mode="growth_priority",
        upload_status="approved" if passed else "pending_review",
    )
    gate = QualityGateResult(video_id=video.video_id, passed=passed, requires_human_review=not passed)
    return LiveGenerationResult(
        video=video, scenes=[], output_path=None, cost=CostBreakdown(script_usd=0.01, voice_usd=0.0),
        render_time_seconds=1.0, quality_gate_result=gate,
        provider_logs=[GenerationLog(provider="openai", model="gpt-4o", prompt_version="v2.0", temperature=0.7, retry_count=0, latency_seconds=1.0, cost_usd=0.01, succeeded=True)],
        blocked_reason=blocked_reason,
    )


def test_run_live_for_channel_writes_review_packages(tmp_path, monkeypatch):
    calls = []

    def fake_generate(channel, topic, output_dir):
        calls.append((channel, topic["topic_id"]))
        return make_fake_result(channel, topic["topic_id"])

    monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)

    summaries = live_run_module.run_live_for_channel("finance", 2, str(tmp_path))
    assert len(summaries) == 2
    assert len(calls) == 2
    assert all(c[0] == "finance" for c in calls)

    review_dir = tmp_path / "review_packages"
    assert review_dir.is_dir()
    assert len(list(review_dir.iterdir())) == 2


def test_run_live_for_channel_respects_count(tmp_path, monkeypatch):
    monkeypatch.setattr(
        live_run_module, "generate_live_video",
        lambda channel, topic, output_dir: make_fake_result(channel, topic["topic_id"]),
    )
    summaries = live_run_module.run_live_for_channel("tech", 1, str(tmp_path))
    assert len(summaries) == 1


def test_channel_summary_line_reports_cost_and_pass_count():
    line = live_run_module.channel_summary_line("finance", 3, 2, 0.045)
    assert "finance" in line
    assert "3" in line
    assert "2" in line


class TestMainExitsNonZeroOnStopWorthyResults:
    """The workflow that invokes this CLI must fail loudly (red X in
    Actions) rather than silently succeed when a video in the batch needs
    a human stop-and-inspect — a render/provider failure, or a
    reject-severity Quality Gate failure (e.g. Tech missing a real screen
    recording)."""

    def test_exits_zero_when_all_videos_pass_cleanly(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir: make_fake_result(channel, topic["topic_id"], passed=True),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "finance", "--count", "1", "--output-dir", str(tmp_path)])
        live_run_module.main()  # should not raise/exit

    def test_exits_nonzero_when_a_video_fails_quality_gate(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir: make_fake_result(channel, topic["topic_id"], passed=False),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "tech", "--count", "1", "--output-dir", str(tmp_path)])
        with pytest.raises(SystemExit) as exc_info:
            live_run_module.main()
        assert exc_info.value.code == 1

    def test_exits_nonzero_when_render_blocked(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir: make_fake_result(
                channel, topic["topic_id"], passed=True, blocked_reason="render failed: simulated",
            ),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "finance", "--count", "1", "--output-dir", str(tmp_path)])
        with pytest.raises(SystemExit) as exc_info:
            live_run_module.main()
        assert exc_info.value.code == 1

    def test_summary_json_still_written_before_exiting(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir: make_fake_result(channel, topic["topic_id"], passed=False),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "finance", "--count", "1", "--output-dir", str(tmp_path)])
        with pytest.raises(SystemExit):
            live_run_module.main()
        assert (tmp_path / "summary.json").is_file()
