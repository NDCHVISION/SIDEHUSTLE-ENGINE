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
from v2.dry_run import STUB_TOPICS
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

    def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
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
        lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(channel, topic["topic_id"]),
    )
    summaries = live_run_module.run_live_for_channel("tech", 1, str(tmp_path))
    assert len(summaries) == 1


class TestTopicIdFilter:
    """NDCH Finance V2 Proof Architecture mission, Phase 6: without this
    filter, --count=1 always selects STUB_TOPICS[channel][0]
    (compound_100mo_20yr), so a newly added topic further down the list
    (e.g. dc_rent_vs_buy_breakeven) could never be rendered on its own —
    exactly what "generate exactly one validation render" of a specific
    new pilot topic requires."""

    def test_topic_id_selects_exactly_that_topic_regardless_of_count(self, tmp_path, monkeypatch):
        calls = []

        def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
            calls.append(topic["topic_id"])
            return make_fake_result(channel, topic["topic_id"])

        monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)
        summaries = live_run_module.run_live_for_channel(
            "finance", count=5, output_dir=str(tmp_path), topic_id="dc_rent_vs_buy_breakeven",
        )
        assert calls == ["dc_rent_vs_buy_breakeven"]
        assert len(summaries) == 1

    def test_unknown_topic_id_raises_rather_than_silently_falling_back(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(channel, topic["topic_id"]),
        )
        with pytest.raises(ValueError, match="no_such_topic"):
            live_run_module.run_live_for_channel(
                "finance", count=1, output_dir=str(tmp_path), topic_id="no_such_topic",
            )

    def test_topic_id_none_preserves_original_count_based_behavior(self, tmp_path, monkeypatch):
        calls = []

        def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
            calls.append(topic["topic_id"])
            return make_fake_result(channel, topic["topic_id"])

        monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)
        live_run_module.run_live_for_channel("finance", count=1, output_dir=str(tmp_path), topic_id=None)
        assert calls == ["compound_100mo_20yr"]

    def test_main_strips_and_treats_empty_string_topic_id_as_unset(self, tmp_path, monkeypatch):
        """The workflow always passes --topic-id (default '' when the
        dispatch input is left blank) — empty string must behave exactly
        like the argument being omitted, not like an unknown topic_id."""
        calls = []

        def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
            calls.append(topic["topic_id"])
            return make_fake_result(channel, topic["topic_id"])

        monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)
        monkeypatch.setattr(
            sys, "argv",
            ["live_run.py", "--channel", "finance", "--count", "1", "--topic-id", "", "--output-dir", str(tmp_path)],
        )
        live_run_module.main()
        assert calls == ["compound_100mo_20yr"]


class TestPromotedExemplarsReachableViaTopicId:
    """Merge-sequence/final-render-readiness mission (2026-07-24/25):
    real GitHub Actions dispatch of --topic-id calc_mortgage_amortization
    failed with 'No topic with topic_id=... found for channel=finance' —
    not a credential problem, but STUB_TOPICS['finance'] (a fourth,
    independent topic registry from finance_graphics.py's
    *_spec_for_topic() functions, has_real_finance_graphic, and
    TEMPLATE_FAMILIES) never having the six PR #8 exemplars added to it,
    so the real CLI/workflow entry point could never find them even
    though every other layer was already correctly wired. Regression test
    for that exact gap."""

    PROMOTED_EXEMPLARS = [
        "calc_mortgage_amortization", "calc_emergency_fund_runway",
        "dc_15yr_vs_30yr_mortgage", "dc_avalanche_vs_snowball",
        "se_credit_card_payment_flow", "se_index_fund_tracking",
    ]

    def test_all_six_promoted_exemplars_present_in_stub_topics(self):
        finance_ids = {t["topic_id"] for t in STUB_TOPICS["finance"]}
        for topic_id in self.PROMOTED_EXEMPLARS:
            assert topic_id in finance_ids, f"{topic_id} missing from STUB_TOPICS['finance']"

    @pytest.mark.parametrize("topic_id", PROMOTED_EXEMPLARS)
    def test_each_promoted_exemplar_resolves_via_run_live_for_channel(self, topic_id, tmp_path, monkeypatch):
        calls = []

        def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
            calls.append(topic["topic_id"])
            return make_fake_result(channel, topic["topic_id"])

        monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)
        summaries = live_run_module.run_live_for_channel(
            "finance", count=5, output_dir=str(tmp_path), topic_id=topic_id,
        )
        assert calls == [topic_id]
        assert len(summaries) == 1

    def test_promoted_exemplar_entries_have_required_fields(self):
        required = {"topic_id", "cluster", "text", "format_id", "hook"}
        by_id = {t["topic_id"]: t for t in STUB_TOPICS["finance"]}
        for topic_id in self.PROMOTED_EXEMPLARS:
            entry = by_id[topic_id]
            assert required.issubset(entry.keys()), f"{topic_id} missing fields: {required - entry.keys()}"
            assert entry["hook"].strip(), f"{topic_id} has an empty hook"

    def test_tech_and_luxury_stub_topics_unchanged_by_this_fix(self):
        """This fix is Finance-only, per mission constraint (do not begin
        Tech or Luxury)."""
        assert len(STUB_TOPICS["tech"]) == 3
        assert len(STUB_TOPICS["luxury"]) == 3


def test_channel_summary_line_reports_cost_and_pass_count():
    line = live_run_module.channel_summary_line("finance", 3, 2, 0.045)
    assert "finance" in line
    assert "3" in line
    assert "2" in line


class TestChannelConfigForVoiceId:
    """Regression test for the confirmed root cause of the first live
    batch's ElevenLabs skip: generate_live_video() was never passed a
    channel_config at all, so voice_id was always None regardless of
    whether ELEVENLABS_VOICE_ID_{CHANNEL} was actually configured."""

    def test_resolves_voice_id_from_channel_specific_env_var(self, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_VOICE_ID_FINANCE", "real_finance_voice_id")
        config = live_run_module._channel_config_for("finance")
        assert config["voice_id"] == "real_finance_voice_id"

    def test_different_channels_resolve_different_env_vars(self, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_VOICE_ID_FINANCE", "finance_voice")
        monkeypatch.setenv("ELEVENLABS_VOICE_ID_TECH", "tech_voice")
        assert live_run_module._channel_config_for("finance")["voice_id"] == "finance_voice"
        assert live_run_module._channel_config_for("tech")["voice_id"] == "tech_voice"

    def test_missing_env_var_resolves_to_none_not_empty_string(self, monkeypatch):
        monkeypatch.delenv("ELEVENLABS_VOICE_ID_LUXURY", raising=False)
        config = live_run_module._channel_config_for("luxury")
        assert config["voice_id"] is None

    def test_run_live_for_channel_passes_channel_config_through(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_VOICE_ID_FINANCE", "real_finance_voice_id")
        captured = {}

        def fake_generate(channel, topic, output_dir, channel_config=None, **kwargs):
            captured["channel_config"] = channel_config
            return make_fake_result(channel, topic["topic_id"])

        monkeypatch.setattr(live_run_module, "generate_live_video", fake_generate)
        live_run_module.run_live_for_channel("finance", 1, str(tmp_path))
        assert captured["channel_config"]["voice_id"] == "real_finance_voice_id"


class TestMainExitsNonZeroOnStopWorthyResults:
    """The workflow that invokes this CLI must fail loudly (red X in
    Actions) rather than silently succeed when a video in the batch needs
    a human stop-and-inspect — a render/provider failure, or a
    reject-severity Quality Gate failure (e.g. Tech missing a real screen
    recording)."""

    def test_exits_zero_when_all_videos_pass_cleanly(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(channel, topic["topic_id"], passed=True),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "finance", "--count", "1", "--output-dir", str(tmp_path)])
        live_run_module.main()  # should not raise/exit

    def test_exits_nonzero_when_a_video_fails_quality_gate(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(channel, topic["topic_id"], passed=False),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "tech", "--count", "1", "--output-dir", str(tmp_path)])
        with pytest.raises(SystemExit) as exc_info:
            live_run_module.main()
        assert exc_info.value.code == 1

    def test_exits_nonzero_when_render_blocked(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            live_run_module, "generate_live_video",
            lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(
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
            lambda channel, topic, output_dir, channel_config=None, **kwargs: make_fake_result(channel, topic["topic_id"], passed=False),
        )
        monkeypatch.setattr(sys, "argv", ["live_run.py", "--channel", "finance", "--count", "1", "--output-dir", str(tmp_path)])
        with pytest.raises(SystemExit):
            live_run_module.main()
        assert (tmp_path / "summary.json").is_file()
