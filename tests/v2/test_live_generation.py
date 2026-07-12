"""
tests/v2/test_live_generation.py
Tests for youtube/v2/live_generation.py — Phase 9's --live orchestrator.

All provider calls are injected fakes (script/voice/footage/render), the
same pattern test_providers.py uses for the lower-level adapters: no
network calls, no API keys, no real cost, no moviepy/ffmpeg dependency
required for this suite. What's under test is the orchestration logic
itself — call order, cost accounting, and above all the Tech
screen-recording rule (docs/v2/TECH_SCREEN_RECORDING.md): a Tech video
must never get a screen_recording scene without a real, human-provided
asset backing it, and must fail the Quality Gate honestly when none exists
rather than silently falling back to stock.

Run: python -m pytest tests/v2/test_live_generation.py -v
"""

import os
from pathlib import Path

import pytest
from v2.live_generation import (
    SECRET_ENV_VAR_NAMES,
    _SCENE_BEATS,
    CostBreakdown,
    build_live_scene_plan,
    contains_secret_shaped_value,
    find_tech_screen_recording,
    generate_live_video,
    redact_known_secrets,
)
from v2.providers import AudioResult, GenerationLog, ScriptResult

FAKE_TOPIC = {
    "topic_id": "test_topic_1", "cluster": "finance.test_cluster",
    "text": "what $100/month becomes after 20 years at 7%",
    "format_id": "finance.math_behind",
    "hook": "Most people think $100/month is too small to matter.",
}

FAKE_TECH_TOPIC = {
    "topic_id": "test_tech_topic_1", "cluster": "tech.test_cluster",
    "text": "turning a real PDF into a course outline with one tool",
    "format_id": "tech.watch_this_tool",
    "hook": "I gave this tool one real PDF. Watch what it built.",
}


class FakeScriptProvider:
    def __init__(self, title="A complete, well-formed title", word_count=100):
        self._title = title
        self._word_count = word_count

    def generate_script(self, prompt):
        return ScriptResult(
            title_a=self._title, title_b="Alt title", description="A real generated description.",
            script="This is the real generated narration script for the video.",
            tags=["finance", "money"], word_count=self._word_count,
            log=GenerationLog(
                provider="openai", model="gpt-4o", prompt_version="v2.0", temperature=0.7,
                retry_count=0, latency_seconds=1.2, cost_usd=0.015, succeeded=True,
            ),
        )


class FakeVoiceProvider:
    def synthesize(self, script, config, output_path):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake mp3 bytes")
        return AudioResult(
            output_path=output_path, provider_used="gtts",
            log=GenerationLog(
                provider="gtts", model="gtts", prompt_version="n/a", temperature=None,
                retry_count=0, latency_seconds=0.5, cost_usd=0.0, succeeded=True,
            ),
        )


def fake_fetch_footage(keywords, count=8, orientation="portrait", topic=""):
    return []  # finance/luxury scenes in these tests use motion_graphic/licensed_stock without real downloads


def make_fake_render_fn(should_succeed=True, output_bytes=b"fake mp4 bytes"):
    def _render(footage_paths, voice_path, script, channel_config, output_path, video_format="short"):
        if not should_succeed:
            raise RuntimeError("simulated render failure")
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(output_bytes)
        return output_path
    return _render


class TestRedactKnownSecrets:
    def test_redacts_configured_secret_value(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-fake-secret-value-for-testing-only")
        text = "the key sk-fake-secret-value-for-testing-only was used"
        assert "sk-fake-secret-value-for-testing-only" not in redact_known_secrets(text)
        assert "[REDACTED]" in redact_known_secrets(text)

    def test_leaves_unrelated_text_untouched(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        text = "nothing secret here"
        assert redact_known_secrets(text) == text

    def test_short_env_values_not_redacted(self, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "abc")  # below the 8-char guard
        text = "abc is a common substring"
        assert redact_known_secrets(text) == text

    def test_all_known_secret_names_covered(self):
        assert "OPENAI_API_KEY" in SECRET_ENV_VAR_NAMES
        assert "YOUTUBE_REFRESH_TOKEN_FINANCE" in SECRET_ENV_VAR_NAMES
        assert "ELEVENLABS_API_KEY" in SECRET_ENV_VAR_NAMES


class TestContainsSecretShapedValue:
    def test_detects_configured_secret(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "pexels-fake-secret-value-testing")
        assert contains_secret_shaped_value("error: pexels-fake-secret-value-testing rejected") is True

    def test_false_when_no_secret_present(self, monkeypatch):
        monkeypatch.delenv("PEXELS_API_KEY", raising=False)
        assert contains_secret_shaped_value("a perfectly ordinary error message") is False


class TestFindTechScreenRecording:
    def test_returns_none_when_dir_env_unset(self, monkeypatch):
        monkeypatch.delenv("TECH_SCREEN_RECORDING_DIR", raising=False)
        assert find_tech_screen_recording("some_topic") is None

    def test_returns_none_when_file_missing(self, tmp_path):
        assert find_tech_screen_recording("nonexistent_topic", directory=str(tmp_path)) is None

    def test_returns_path_when_real_file_exists(self, tmp_path):
        recording = tmp_path / "test_tech_topic_1.mp4"
        recording.write_bytes(b"fake recording bytes")
        result = find_tech_screen_recording("test_tech_topic_1", directory=str(tmp_path))
        assert result == str(recording)

    def test_never_returns_a_different_topics_recording(self, tmp_path):
        (tmp_path / "other_topic.mp4").write_bytes(b"x")
        assert find_tech_screen_recording("test_tech_topic_1", directory=str(tmp_path)) is None


class TestBuildLiveScenePlan:
    def test_tech_without_recording_never_uses_screen_recording(self):
        scenes = build_live_scene_plan("tech", "vid_1", "tech.fmt", "topic_1", screen_recording_path=None)
        assert all(s.media_type != "screen_recording" for s in scenes)

    def test_tech_with_recording_uses_screen_recording_for_proof_scene(self, tmp_path):
        recording = str(tmp_path / "topic_1.mp4")
        scenes = build_live_scene_plan("tech", "vid_1", "tech.fmt", "topic_1", screen_recording_path=recording)
        proof_scenes = [s for s in scenes if s.purpose == "proof"]
        assert proof_scenes[0].media_type == "screen_recording"
        assert proof_scenes[0].source_asset_ids == [recording]

    def test_finance_never_uses_screen_recording_even_if_a_path_is_passed(self):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.fmt", "topic_1", screen_recording_path="/fake/path.mp4")
        assert all(s.media_type != "screen_recording" for s in scenes)

    def test_finance_scenes_resolve_to_licensed_stock_not_a_stub_only_type(self):
        """Regression test for the confirmed first-live-batch bug: Finance
        scenes were resolving to 'motion_graphic' (CHANNEL_ALLOWED_MEDIA's
        first entry), which has no real asset-producing implementation in
        --live mode, so no search_query was ever built, fetch_footage()
        was never called, and generate_video.py fell back to a solid
        black frame (confirmed via ffprobe: ~41kbps video bitrate on the
        actual rendered output). licensed_stock is the only media type
        with a real live-mode asset source for Finance."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.fmt", "topic_1", screen_recording_path=None)
        assert all(s.media_type == "licensed_stock" for s in scenes)
        assert all(s.search_query is not None for s in scenes)

    def test_luxury_scenes_resolve_to_licensed_stock(self):
        scenes = build_live_scene_plan("luxury", "vid_1", "luxury.fmt", "topic_1", screen_recording_path=None)
        assert all(s.media_type == "licensed_stock" for s in scenes)
        assert all(s.search_query is not None for s in scenes)

    def test_tech_non_proof_scenes_resolve_to_licensed_stock_when_no_recording(self):
        scenes = build_live_scene_plan("tech", "vid_1", "tech.fmt", "topic_1", screen_recording_path=None)
        non_proof = [s for s in scenes if s.purpose != "proof"]
        assert all(s.media_type == "licensed_stock" for s in non_proof)

    def test_tech_hook_and_explanation_scenes_still_licensed_stock_even_with_recording(self, tmp_path):
        """Only the proof scene should use the screen recording — the
        hook/explanation beats still need real footage of their own."""
        recording = str(tmp_path / "topic_1.mp4")
        scenes = build_live_scene_plan("tech", "vid_1", "tech.fmt", "topic_1", screen_recording_path=recording)
        non_proof = [s for s in scenes if s.purpose != "proof"]
        assert all(s.media_type == "licensed_stock" for s in non_proof)

    def test_no_scene_ever_resolves_to_a_stub_only_media_type(self):
        """No CHANNEL_ALLOWED_MEDIA entry outside LIVE_MODE_CAPABLE_MEDIA
        should ever appear on a live-generated scene, for any channel —
        those types have no real renderer and would silently starve
        generate_video.py of footage."""
        from v2.live_generation import LIVE_MODE_CAPABLE_MEDIA
        for channel, fmt in [("finance", "finance.fmt"), ("tech", "tech.fmt"), ("luxury", "luxury.fmt")]:
            scenes = build_live_scene_plan(channel, "vid_1", fmt, "topic_1", screen_recording_path=None)
            assert all(s.media_type in LIVE_MODE_CAPABLE_MEDIA for s in scenes)


class TestGenerateLiveVideoFullFlow:
    def test_finance_video_generates_successfully(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert result.output_path is not None
        assert Path(result.output_path).is_file()
        assert result.blocked_reason is None
        assert result.video.channel == "finance"

    def test_finance_video_actually_calls_fetch_footage(self, tmp_path):
        """Regression test for the confirmed bug: fetch_footage_fn was
        never invoked at all for Finance/Luxury because scenes never
        resolved to media_type='licensed_stock'. Real footage must
        actually be requested, not silently skipped."""
        calls = []

        def tracking_fetch_footage(keywords, count=8, orientation="portrait", topic=""):
            calls.append((tuple(keywords), count, topic))
            return ["/fake/footage_1.mp4"]

        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=tracking_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert len(calls) == len(_SCENE_BEATS)  # one fetch per scene, all licensed_stock
        assert result.video.channel == "finance"
        assert all(s.media_type == "licensed_stock" for s in result.scenes)
        assert result.video.monetization_mode == "growth_priority"

    def test_cost_breakdown_includes_script_and_voice(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert result.cost.script_usd == 0.015
        assert result.cost.voice_usd == 0.0
        assert result.cost.total_usd == pytest.approx(0.015)

    def test_render_failure_sets_blocked_reason_and_no_output_path(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(should_succeed=False),
        )
        assert result.output_path is None
        assert result.blocked_reason is not None
        assert "render failed" in result.blocked_reason

    def test_render_failure_error_message_never_contains_a_configured_secret(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-should-never-appear-in-output")

        def leaky_render_fn(footage_paths, voice_path, script, channel_config, output_path, video_format="short"):
            raise RuntimeError("upstream call failed using key sk-should-never-appear-in-output")

        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=leaky_render_fn,
        )
        assert "sk-should-never-appear-in-output" not in result.blocked_reason

    def test_tech_video_without_screen_recording_fails_quality_gate_honestly(self, tmp_path, monkeypatch):
        """The core Phase 10 guarantee: no real screen recording available
        means the Tech video is honestly flagged, never silently backed by
        stock footage pretending to be a demonstration."""
        monkeypatch.delenv("TECH_SCREEN_RECORDING_DIR", raising=False)
        result = generate_live_video(
            channel="tech", topic=FAKE_TECH_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A real complete tech title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert result.tech_screen_recording_used is None
        assert any(
            c.name == "tech_demonstration_has_screen_recording"
            for c in result.quality_gate_result.failed_checks
        )
        assert result.quality_gate_result.passed is False
        assert result.video.upload_status == "pending_review"
        assert all(s.media_type != "screen_recording" for s in result.scenes)

    def test_tech_video_with_real_screen_recording_can_satisfy_that_check(self, tmp_path):
        recording_dir = tmp_path / "recordings"
        recording_dir.mkdir()
        recording_file = recording_dir / f"{FAKE_TECH_TOPIC['topic_id']}.mp4"
        recording_file.write_bytes(b"real recording bytes")

        import v2.live_generation as live_gen_module
        monkey_original = live_gen_module.find_tech_screen_recording
        live_gen_module.find_tech_screen_recording = lambda topic_id, directory=None: (
            str(recording_file) if topic_id == FAKE_TECH_TOPIC["topic_id"] else None
        )
        try:
            result = generate_live_video(
                channel="tech", topic=FAKE_TECH_TOPIC, output_dir=str(tmp_path),
                script_provider=FakeScriptProvider(title="A real complete tech title"),
                voice_provider=FakeVoiceProvider(),
                fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
            )
        finally:
            live_gen_module.find_tech_screen_recording = monkey_original

        assert result.tech_screen_recording_used == str(recording_file)
        assert not any(
            c.name == "tech_demonstration_has_screen_recording"
            for c in result.quality_gate_result.failed_checks
        )

    def test_video_never_auto_approved_when_gate_requires_review(self, tmp_path):
        result = generate_live_video(
            channel="tech", topic=FAKE_TECH_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A real complete tech title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        if result.quality_gate_result.requires_human_review or not result.quality_gate_result.passed:
            assert result.video.upload_status != "approved"

    def test_monetization_mode_always_growth_priority_in_live_mode(self, tmp_path):
        result = generate_live_video(
            channel="luxury", topic={
                "topic_id": "test_luxury_topic", "cluster": "luxury.test",
                "text": "why the quiet car costs more", "format_id": "luxury.old_vs_new_money",
                "hook": "The quietest car in the lot is often the priciest.",
            },
            output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A quiet, expensive car title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert result.video.monetization_mode == "growth_priority"
        assert result.video.upload_status != "uploaded"  # never auto-uploads


class TestCostBreakdown:
    def test_total_usd_sums_all_components(self):
        cost = CostBreakdown(script_usd=0.02, voice_usd=0.05, footage_usd=0.0, render_usd=0.0)
        assert cost.total_usd == pytest.approx(0.07)

    def test_total_usd_handles_none_script_cost(self):
        cost = CostBreakdown(script_usd=None, voice_usd=0.05)
        assert cost.total_usd == pytest.approx(0.05)
