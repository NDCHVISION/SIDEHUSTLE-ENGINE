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
import shutil
import subprocess
from pathlib import Path

import pytest
from v2.live_generation import (
    SECRET_ENV_VAR_NAMES,
    _SCENE_BEATS,
    CostBreakdown,
    _build_footage_text_presence_estimates,
    build_live_scene_plan,
    contains_secret_shaped_value,
    find_tech_screen_recording,
    generate_live_video,
    measure_visual_variance,
    redact_known_secrets,
)
from v2.providers import AudioResult, GenerationLog, ScriptResult
from v2.quality_gate import VISUAL_VARIANCE_REJECT_BELOW
from v2.schema import SceneRecord

_HAS_FFMPEG = shutil.which("ffmpeg") is not None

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
            # "based on these assumptions" satisfies check_script_evidence_
            # alignment()'s required-qualifier-language heuristic (Canonical
            # Evidence Contract mission) — without it, any test using a
            # real-contract topic_id (compound_100mo_20yr,
            # dc_rent_vs_buy_breakeven) would have this fixed, number-free
            # script legitimately blocked before voice/render, since it's
            # missing the required qualifier. This fixture doesn't exercise
            # evidence-alignment behavior itself (see
            # test_canonical_evidence.py / TestEvidenceGroundingIntegration
            # for that), so it should default to passing alignment.
            script="This is the real generated narration script for the video, based on these assumptions and computed results.",
            tags=["finance", "money"], word_count=self._word_count,
            log=GenerationLog(
                provider="openai", model="gpt-4o", prompt_version="v2.0", temperature=0.7,
                retry_count=0, latency_seconds=1.2, cost_usd=0.015, succeeded=True,
            ),
        )


REAL_TOPIC_WITH_CONTRACT = {
    "topic_id": "compound_100mo_20yr", "cluster": "finance.compound_interest",
    "text": "what $100/month becomes after 20 years at 7%", "format_id": "finance.math_behind",
    "hook": "Most people think $100/month is too small to matter.",
}

REAL_SYSTEM_EXPLANATION_TOPIC = {
    "topic_id": "se_how_banks_make_money", "cluster": "finance.banking_system",
    "text": "how does a bank actually make money from your deposit", "format_id": "finance.system_explanation",
    "hook": "Your bank pays you almost nothing on your savings.",
}


class SequencedScriptProvider:
    """Returns a different ScriptResult script text on each successive
    call — used to test the Canonical Evidence Contract mission's
    generate-then-check-then-regenerate retry loop without a real LLM.
    The final entry repeats if more calls happen than entries provided."""

    def __init__(self, scripts, title="A complete real title"):
        self._scripts = list(scripts)
        self.call_count = 0
        self._title = title

    def generate_script(self, prompt):
        text = self._scripts[min(self.call_count, len(self._scripts) - 1)]
        self.call_count += 1
        return ScriptResult(
            title_a=self._title, title_b="Alt title", description="A real generated description.",
            script=text, tags=["finance", "money"], word_count=len(text.split()),
            log=GenerationLog(
                provider="openai", model="gpt-4o", prompt_version="v2.0", temperature=0.7,
                retry_count=0, latency_seconds=1.2, cost_usd=0.015, succeeded=True,
            ),
        )


class FakeVoiceProvider:
    def __init__(self, fallback_reason="missing_voice_id"):
        self._fallback_reason = fallback_reason

    def synthesize(self, script, config, output_path):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake mp3 bytes")
        return AudioResult(
            output_path=output_path, provider_used="gtts",
            log=GenerationLog(
                provider="gtts", model="gtts", prompt_version="n/a", temperature=None,
                retry_count=0, latency_seconds=0.5, cost_usd=0.0, succeeded=True,
            ),
            preferred_provider="elevenlabs", attempted_providers=["gtts"],
            fallback_reason=self._fallback_reason,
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


class TestPilotBeatTableRescalesToEstimatedNarrationLength:
    """Direct regression test for a real defect the validation render
    caught (2026-07-14, GitHub Actions run 29373015713): the real script
    came back shorter (76 words / 27.97s of real narration) than
    _PILOT_SCENE_BEATS' fixed 32.0s assumption, so PAYOFF_GRAPHIC's
    29-32s window fell entirely past the end of the actual rendered
    video and scene_fulfillment correctly reported it missing. Every
    pilot scene's window must now scale with the real script's estimated
    length instead of a hardcoded absolute timeline."""

    def test_no_estimate_leaves_pilot_windows_unchanged(self):
        """Default (no estimated_duration_seconds passed) — every
        existing direct caller of build_live_scene_plan is completely
        unaffected."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        payoff = next(s for s in scenes if s.purpose_family == "payoff")
        assert payoff.narration_start == 27.0
        assert payoff.narration_end == 31.0
        brand_close = next(s for s in scenes if s.purpose_family == "brand_close")
        assert brand_close.narration_start == 31.0
        assert brand_close.narration_end == 33.0

    def test_shorter_estimate_shrinks_every_scene_proportionally_and_payoff_still_has_a_window(self):
        scenes = build_live_scene_plan(
            "finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None,
            estimated_duration_seconds=28.0,  # matches the real validation render's ~27.97s
        )
        payoff = next(s for s in scenes if s.purpose_family == "payoff")
        hook = next(s for s in scenes if s.purpose_family == "hook")
        brand_close = next(s for s in scenes if s.purpose_family == "brand_close")
        assert brand_close.narration_end == pytest.approx(28.0)  # brand_close is the final beat now
        assert payoff.narration_start < payoff.narration_end  # a real, non-empty window
        assert hook.narration_end < 4.0  # scaled down along with everything else

    def test_longer_estimate_stretches_every_scene_proportionally(self):
        scenes = build_live_scene_plan(
            "finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None,
            estimated_duration_seconds=40.0,
        )
        brand_close = next(s for s in scenes if s.purpose_family == "brand_close")
        assert brand_close.narration_end == pytest.approx(40.0)

    def test_scenes_stay_contiguous_and_non_overlapping_after_rescale(self):
        scenes = build_live_scene_plan(
            "finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None,
            estimated_duration_seconds=25.0,
        )
        ordered = sorted(scenes, key=lambda s: s.narration_start)
        for prev, nxt in zip(ordered, ordered[1:]):
            assert prev.narration_end == pytest.approx(nxt.narration_start)

    def test_extremely_short_estimate_is_floored_not_collapsed_to_zero(self):
        scenes = build_live_scene_plan(
            "finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None,
            estimated_duration_seconds=0.5,
        )
        payoff = next(s for s in scenes if s.purpose_family == "payoff")
        assert payoff.narration_end > 10.0  # floored at _MIN_PILOT_TIMELINE_SCALE, not driven to ~0

    def test_non_pilot_topic_ignores_the_estimate_entirely(self):
        """Only compound_100mo_20yr (the one topic family_for_topic()
        recognizes) rescales — every other Finance topic keeps its
        original fixed _SCENE_BEATS windows regardless of what estimate
        is passed."""
        scenes = build_live_scene_plan(
            "finance", "vid_1", "finance.hidden_cost", "mortgage_30yr_interest", screen_recording_path=None,
            estimated_duration_seconds=10.0,
        )
        explanation = next(s for s in scenes if s.purpose == "explanation")
        assert explanation.narration_end == 32.0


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


class TestCanonicalEvidenceContractGrounding:
    """NDCH Finance V2 Canonical Evidence Contract mission — script
    generation grounded in real computed evidence, with bounded retries
    that regenerate on alignment failure, and a refusal to silently
    proceed to voice/render if evidence alignment never passes."""

    _BAD_SCRIPT = "It takes 7 to 10 years for this to work out."
    _GOOD_SCRIPT = (
        "You contributed $24,000. Compounding added $28,093. The final balance is $52,093. "
        "Results depend on the stated 7% annual return assumption."
    )

    def test_contract_built_for_a_topic_with_real_evidence(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SCRIPT]), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.canonical_evidence_contract is not None
        assert result.canonical_evidence_contract["topic_id"] == "compound_100mo_20yr"

    def test_no_contract_for_a_topic_without_real_evidence(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.canonical_evidence_contract is None
        assert result.script_evidence_alignment is None

    def test_grounded_script_passes_on_first_attempt(self, tmp_path):
        provider = SequencedScriptProvider([self._GOOD_SCRIPT])
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=provider, voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert provider.call_count == 1
        assert result.script_evidence_alignment_attempts == 1
        assert result.script_evidence_alignment["passed"] is True
        assert result.blocked_reason is None

    def test_retries_and_recovers_after_a_correction(self, tmp_path):
        """A bad first attempt followed by a good second attempt (as if
        the correction prompt worked) must succeed, not block."""
        provider = SequencedScriptProvider([self._BAD_SCRIPT, self._GOOD_SCRIPT])
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=provider, voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert provider.call_count == 2
        assert result.script_evidence_alignment_attempts == 2
        assert result.script_evidence_alignment["passed"] is True
        assert result.blocked_reason is None

    def test_retry_exhaustion_blocks_generation_before_voice(self, tmp_path):
        """'Do not silently accept unsupported output after retry
        exhaustion' — a script provider that ALWAYS returns a bad script
        must block, and voice synthesis must never be attempted."""
        class TrackingVoiceProvider:
            def __init__(self):
                self.called = False

            def synthesize(self, script, config, output_path):
                self.called = True
                raise AssertionError("voice synthesis must never be called after evidence alignment fails")

        provider = SequencedScriptProvider([self._BAD_SCRIPT, self._BAD_SCRIPT, self._BAD_SCRIPT])
        voice_provider = TrackingVoiceProvider()
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=provider, voice_provider=voice_provider,
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert voice_provider.called is False
        assert result.output_path is None
        assert result.blocked_reason is not None
        assert "evidence alignment" in result.blocked_reason
        assert result.quality_gate_result.passed is False
        assert result.script_evidence_alignment["passed"] is False

    def test_retry_is_bounded_not_infinite(self, tmp_path):
        provider = SequencedScriptProvider([self._BAD_SCRIPT] * 10)
        generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=provider, voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert provider.call_count == 3  # 1 initial attempt + 2 retries, never more

    def test_cross_modal_alignment_present_for_a_real_topic(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SCRIPT]), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.cross_modal_alignment is not None
        assert "passed" in result.cross_modal_alignment

    def test_never_uploads_and_affiliate_stays_disabled_even_when_blocked(self, tmp_path):
        provider = SequencedScriptProvider([self._BAD_SCRIPT, self._BAD_SCRIPT, self._BAD_SCRIPT])
        result = generate_live_video(
            channel="finance", topic=REAL_TOPIC_WITH_CONTRACT, output_dir=str(tmp_path),
            script_provider=provider, voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.video.monetization_mode == "growth_priority"
        assert result.video.upload_status != "uploaded"
        assert result.video.upload_status != "approved"


class TestSystemExplanationPilot:
    """NDCH Proof Engine V1 mission — se_how_banks_make_money, the System
    Explanation family's first real pilot topic. Reuses the same
    generate-then-check-then-regenerate grounding as Decision Comparison,
    confirming it generalizes to a family whose canonical spec is
    structural (stage_count) rather than purely numeric."""

    # NDCH Proof Engine bank-interest pilot correction mission
    # (2026-07-20): the original fixture ("You deposit ten thousand
    # dollars... the bank lends nine thousand dollars to borrowers...")
    # modeled the exact one-deposit-to-one-loan narrative this mission
    # corrects. Rewritten to the corrected framing — funding pool, gross
    # interest spread (never "the bank keeps"), and the required
    # not-pure-profit qualification.
    _GOOD_SYSTEM_EXPLANATION_SCRIPT = (
        "Your deposit helps fund the bank, combined with other funding and capital. Under a "
        "simplified illustrative example, the bank might pay you half a percent while lending at "
        "six percent. On ten thousand dollars in funding, that is about fifty dollars paid to you "
        "and five hundred forty dollars earned on nine thousand dollars lent — a gross interest "
        "spread of about four hundred ninety dollars. But that spread is not pure profit — banks "
        "still absorb operating costs, regulation, and loan losses. Actual rates vary by bank and "
        "account type."
    )

    def test_contract_built_for_the_system_explanation_topic(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_SYSTEM_EXPLANATION_TOPIC, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SYSTEM_EXPLANATION_SCRIPT]),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.canonical_evidence_contract is not None
        assert result.canonical_evidence_contract["topic_id"] == "se_how_banks_make_money"
        assert result.canonical_evidence_contract["proof_family"] == "system_explanation"

    def test_all_scenes_use_motion_graphic_for_the_flow_chain_beats(self, tmp_path):
        """hook/proof/payoff all reuse render_hook_reveal_clip — confirms
        the Flow Diagram module needed no new rendering technique."""
        result = generate_live_video(
            channel="finance", topic=REAL_SYSTEM_EXPLANATION_TOPIC, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SYSTEM_EXPLANATION_SCRIPT]),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        graphic_scenes = [s for s in result.scenes if s.purpose_family in ("hook", "proof", "payoff", "brand_close")]
        assert graphic_scenes
        assert all(s.media_type == "motion_graphic" for s in graphic_scenes)

    def test_explanation_beat_also_uses_motion_graphic_not_stock_footage(self, tmp_path):
        """NDCH Proof Engine System Explanation final defect correction
        mission (2026-07-21): a real, confirmed defect — the explanation
        beat's stock footage showed visible handwritten planner text
        ("WORK WORK WORK," "Sleep!!! Eat Relax SPA Sleep") that both the
        query pool and the non-OCR text-presence heuristic missed. Fixed
        by eliminating footage sourcing entirely for this beat/topic — a
        designed graphic (no fabricated net-profit number) replaces it."""
        result = generate_live_video(
            channel="finance", topic=REAL_SYSTEM_EXPLANATION_TOPIC, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SYSTEM_EXPLANATION_SCRIPT]),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        explanation_scenes = [s for s in result.scenes if s.purpose_family == "explanation"]
        assert explanation_scenes
        assert all(s.media_type == "motion_graphic" for s in explanation_scenes)

    def test_never_uploads_and_affiliate_stays_disabled(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_SYSTEM_EXPLANATION_TOPIC, output_dir=str(tmp_path),
            script_provider=SequencedScriptProvider([self._GOOD_SYSTEM_EXPLANATION_SCRIPT]),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.video.monetization_mode == "growth_priority"
        assert result.video.upload_status != "uploaded"


class TestCostBreakdown:
    def test_total_usd_sums_all_components(self):
        cost = CostBreakdown(script_usd=0.02, voice_usd=0.05, footage_usd=0.0, render_usd=0.0)
        assert cost.total_usd == pytest.approx(0.07)

    def test_total_usd_handles_none_script_cost(self):
        cost = CostBreakdown(script_usd=None, voice_usd=0.05)
        assert cost.total_usd == pytest.approx(0.05)


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
def fake_search_footage_selected(provider="pexels"):
    """A fake search_footage_fn that returns exactly one real, selected
    candidate per call — for tests proving the hybrid (footage + graphic)
    path works when footage search succeeds. Writes an actual small file
    (rather than a fake nonexistent path) so anything that needs real
    bytes on disk — live_generation.py's hybrid background resolver
    hashes the file via hashlib.sha256 — has something real to read.
    Each call writes distinct bytes so repeated calls (e.g. the hook and
    proof scenes' separate hybrid-background searches) don't collide on
    file hash."""
    import tempfile
    import fetch_footage as _ff

    call_count = {"n": 0}

    def _search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
        call_count["n"] += 1
        fd, path = tempfile.mkstemp(prefix="fake_footage_", suffix=f"_{call_count['n']}.mp4")
        os.close(fd)
        Path(path).write_bytes(f"fake footage bytes {call_count['n']}".encode())
        return [_ff.FootageCandidate(
            provider=provider, download_url="https://example.com/clip.mp4",
            page_url="https://example.com/page", license="Test License",
            query=keywords[0] if keywords else "", selected=True,
            local_path=path,
        )]
    return _search


def fake_search_footage_empty(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
    """A fake search_footage_fn that finds nothing usable — for tests
    proving the explicit, logged fallback to the real counter graphic."""
    return []


class TestFinanceGraphicWiredIntoRealPipeline:
    """End-to-end proof of the Director's hybrid sourcing for the
    compound-growth reel — the 5-scene attention-architecture pilot
    (HOOK_HYBRID/PROOF_GRAPHIC/ATTENTION_RESET/EXPLANATION_FOOTAGE/
    PAYOFF_GRAPHIC, see live_generation.py's _PILOT_SCENE_BEATS): hook and
    proof each layer the code-generated graphic over a real atmospheric
    footage background, reset is pure footage (a text-free breath after
    proof), explanation keeps real free footage (with the counter graphic
    as an explicit, logged fallback), and payoff holds the final value
    alone. Scenes are looked up by purpose_family (the coarse category
    the pilot table sets) rather than the fine purpose label, since the
    fine label ("HOOK_HYBRID" etc.) is pilot-specific editorial text, not
    a stable identifier. Script/voice/render are faked (no OpenAI/
    ElevenLabs/render-encoder calls needed to prove this wiring), but
    motion-graphic rendering is 100% real."""

    REAL_COMPOUND_TOPIC = {
        "topic_id": "compound_100mo_20yr", "cluster": "finance.compound_interest",
        "text": "what $100/month becomes after 20 years at 7%", "format_id": "finance.math_behind",
        "hook": "Most people think $100/month is too small to matter. Here's the actual number after 20 years.",
    }

    def test_proof_scene_resolves_to_motion_graphic_for_known_topic(self, tmp_path):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        proof_scene = next(s for s in scenes if s.purpose_family == "proof")
        assert proof_scene.media_type == "motion_graphic"

    def test_hook_scene_plans_motion_graphic_not_licensed_stock(self, tmp_path):
        """Editorial direction: the hook beat is the code-generated
        stacking numeric reveal, never generic footage — see
        visual_director.py's dedicated hook branch."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        hook_scene = next(s for s in scenes if s.purpose_family == "hook")
        assert hook_scene.media_type == "motion_graphic"

    def test_explanation_scene_plans_licensed_stock_not_forced_to_graphics(self, tmp_path):
        """The earlier over-correction this pass fixed: explanation must
        still be planned as free-footage-eligible (licensed_stock), not
        silently forced to motion_graphic just because the topic has a
        template."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        explanation_scene = next(s for s in scenes if s.purpose_family == "explanation")
        assert explanation_scene.media_type == "licensed_stock"

    def test_reset_scene_plans_licensed_stock_pure_footage(self, tmp_path):
        """The attention-reset beat: pure footage, no graphic layer at
        all — the perceptual breath after proof's dense teaching."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        reset_scene = next(s for s in scenes if s.purpose_family == "reset")
        assert reset_scene.media_type == "licensed_stock"
        assert reset_scene.visual_source_strategy["hybrid_enabled"] is False

    def test_payoff_scene_plans_motion_graphic_and_now_hybrid(self, tmp_path):
        """Editorial direction (review of the 2026-07-14 validation
        render, item 8): payoff is no longer a bare number on a vacant
        black frame — it's hybrid, a darkened continuation of proof's
        atmospheric footage, while the number itself stays the dominant
        element via the darkest overlay of any hybrid scene."""
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        payoff_scene = next(s for s in scenes if s.purpose_family == "payoff")
        assert payoff_scene.media_type == "motion_graphic"
        assert payoff_scene.visual_source_strategy["hybrid_enabled"] is True

    def test_brand_close_scene_plans_motion_graphic_not_hybrid(self, tmp_path):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        brand_close_scene = next(s for s in scenes if s.purpose_family == "brand_close")
        assert brand_close_scene.media_type == "motion_graphic"
        assert brand_close_scene.visual_source_strategy["hybrid_enabled"] is False

    @pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
    def test_short_real_narration_still_produces_a_real_payoff_window(self, tmp_path):
        """Integration-level regression test for the real defect the
        first validation render caught (GitHub Actions run 29373015713):
        real narration shorter than the pilot table's fixed 32.0s
        assumption must not starve the payoff scene of its window inside
        the real generate_live_video() flow. Uses a real, ffmpeg-probeable
        audio file (not FakeVoiceProvider's placeholder bytes, which
        _probe_duration_seconds correctly can't read — the real fix
        rescales against the REAL measured audio duration, not a
        word-count guess, so this test needs a real duration to measure)."""
        class ShortRealAudioVoiceProvider:
            def synthesize(self, script, config, output_path):
                import subprocess as _subprocess
                from v2.providers import AudioResult, GenerationLog
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                _subprocess.run(
                    ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "28", output_path],
                    capture_output=True, check=True,
                )
                return AudioResult(
                    output_path=output_path, provider_used="gtts",
                    log=GenerationLog(provider="gtts", model="gtts", prompt_version="n/a", temperature=None, retry_count=0, latency_seconds=0.5, cost_usd=0.0, succeeded=True),
                    preferred_provider="elevenlabs", attempted_providers=["gtts"], fallback_reason="missing_voice_id",
                )

        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title", word_count=76),
            voice_provider=ShortRealAudioVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        payoff_scene = next(s for s in result.scenes if s.purpose_family == "payoff")
        assert payoff_scene.narration_start < payoff_scene.narration_end
        assert payoff_scene.narration_end < 33.0  # scaled down to fit the real ~28s narration
        brand_close_scene = next(s for s in result.scenes if s.purpose_family == "brand_close")
        assert brand_close_scene.narration_start < brand_close_scene.narration_end
        assert brand_close_scene.narration_end == pytest.approx(28.0, abs=0.5)

    def test_hook_and_proof_scenes_are_hybrid_with_atmospheric_background(self, tmp_path):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        hook_scene = next(s for s in scenes if s.purpose_family == "hook")
        proof_scene = next(s for s in scenes if s.purpose_family == "proof")
        assert hook_scene.visual_source_strategy["primary_source"] == "motion_graphics"
        assert hook_scene.visual_source_strategy["secondary_source"] is None
        assert hook_scene.visual_source_strategy["hybrid_enabled"] is True
        assert len(hook_scene.visual_source_strategy["search_queries"]) > 0  # background-layer search, not content
        assert proof_scene.visual_source_strategy["hybrid_enabled"] is True

    def test_explanation_scene_carries_a_visual_source_strategy_with_fallback(self, tmp_path):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.math_behind", "compound_100mo_20yr", screen_recording_path=None)
        explanation_scene = next(s for s in scenes if s.purpose_family == "explanation")
        assert explanation_scene.visual_source_strategy is not None
        assert explanation_scene.visual_source_strategy["primary_source"] == "free_footage"
        assert explanation_scene.visual_source_strategy["secondary_source"] == "motion_graphics"
        assert len(explanation_scene.visual_source_strategy["search_queries"]) > 0
        assert len(explanation_scene.visual_source_strategy["exclusions"]) > 0

    def test_unknown_finance_topic_still_falls_back_to_licensed_stock(self):
        scenes = build_live_scene_plan("finance", "vid_1", "finance.hidden_cost", "mortgage_30yr_interest", screen_recording_path=None)
        proof_scene = next(s for s in scenes if s.purpose == "proof")
        assert proof_scene.media_type == "licensed_stock"
        assert proof_scene.purpose_family is None  # not a pilot topic — no coarse/fine label split

    def test_full_generate_live_video_actually_renders_a_real_graphic_file_for_proof(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        proof_scene = next(s for s in result.scenes if s.purpose_family == "proof")
        assert proof_scene.media_type == "motion_graphic"
        assert len(proof_scene.source_asset_ids) == 1
        graphic_path = proof_scene.source_asset_ids[0]
        assert Path(graphic_path).is_file()
        # Hybrid: the background layer is a SEPARATE real asset, resolved
        # via live_generation.py's _resolve_hybrid_background, never mixed
        # into source_asset_ids (which stays the foreground graphic only).
        assert proof_scene.background_asset_id is not None
        assert Path(proof_scene.background_asset_id).is_file()

    def test_rendered_graphic_is_not_static(self, tmp_path):
        """Cross-validated with measure_visual_variance — the graphic
        must show real motion, not repeat the black-screen failure mode."""
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        proof_scene = next(s for s in result.scenes if s.purpose_family == "proof")
        variance = measure_visual_variance(proof_scene.source_asset_ids[0])
        assert variance is not None
        assert variance > 0.0

    def test_hook_reveal_graphic_is_not_static(self, tmp_path):
        """Same real-motion check as the proof counter, applied to the
        new hook reveal — it stacks three text stages over 4 real
        seconds, not a single unmoving frame."""
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        hook_scene = next(s for s in result.scenes if s.purpose_family == "hook")
        assert hook_scene.media_type == "motion_graphic"
        assert Path(hook_scene.source_asset_ids[0]).is_file()
        variance = measure_visual_variance(hook_scene.source_asset_ids[0])
        assert variance is not None
        assert variance > 0.0

    def test_search_footage_fn_called_for_hybrid_backgrounds_and_footage_eligible_scenes(self, tmp_path):
        """Hook, proof, and payoff each need exactly ONE search call for
        their own hybrid BACKGROUND footage (never for their actual
        taught content — that's the code-generated graphic); reset and
        explanation each need one footage-primary search; brand_close
        never searches at all (text-only, no background)."""
        captured_calls = []

        def tracking_search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            captured_calls.append(keywords)
            return fake_search_footage_selected()(keywords, count, topic, orientation, exclusions)

        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=tracking_search,
            render_fn=make_fake_render_fn(),
        )
        assert len(captured_calls) == 5  # hook bg + proof bg + payoff bg + reset + explanation
        hook_scene = next(s for s in result.scenes if s.purpose_family == "hook")
        assert hook_scene.media_type == "motion_graphic"
        assert hook_scene.background_asset_id is not None

    def test_explanation_uses_real_footage_when_search_succeeds(self, tmp_path):
        """The core restoration an earlier pass made: when free footage is
        genuinely available, explanation actually uses it."""
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        scene = next(s for s in result.scenes if s.purpose_family == "explanation")
        assert scene.media_type == "licensed_stock"
        assert len(scene.source_asset_ids) == 1
        assert Path(scene.source_asset_ids[0]).is_file()

    def test_search_footage_called_with_scene_search_queries_and_exclusions(self, tmp_path):
        captured_calls = []

        def tracking_search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            captured_calls.append({"keywords": keywords, "exclusions": exclusions})
            return fake_search_footage_selected()(keywords, count, topic, orientation, exclusions)

        generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=tracking_search,
            render_fn=make_fake_render_fn(),
        )
        assert len(captured_calls) == 5  # hook bg + proof bg + payoff bg + reset + explanation
        for call in captured_calls:
            assert len(call["keywords"]) > 0
            assert len(call["exclusions"]) > 0
            for banned in ("trader", "crypto", "luxury car"):
                assert not any(banned in kw.lower() for kw in call["keywords"])

    def test_fetch_footage_never_called_for_finance_graphics_topic(self, tmp_path):
        """The old, plain fetch_footage_fn path is only for scenes with
        no Director-driven fallback strategy — a compound_100mo_20yr
        video should route entirely through search_footage_fn instead."""
        calls = []

        def tracking_fetch_footage(keywords, count=8, orientation="portrait", topic=""):
            calls.append(keywords)
            return ["/should/never/be/used.mp4"]

        generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=tracking_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert calls == []

    def test_footage_search_report_is_populated(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert len(result.footage_search_report) == 5  # hook bg + proof bg + payoff bg + reset + explanation
        assert all(c.selected for c in result.footage_search_report)

    def test_fallback_to_graphic_when_footage_search_finds_nothing(self, tmp_path):
        """The explicit, logged fallback: when the PRIMARY-content footage
        search (reset, explanation — count=2 calls) genuinely comes up
        empty, those scenes fall back to the real counter graphic — never
        to generic/unrelated stock, and never silently. Hook/proof/
        payoff's own hybrid BACKGROUND search (a separate, smaller
        count=1 call) still succeeds here — a hybrid scene's background-
        resolution failure fails the whole run outright instead (a
        different, harder failure mode, covered separately below), which
        is not what this test is about."""
        def mixed_search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            if count == 1:
                return fake_search_footage_selected()(keywords, count, topic, orientation, exclusions)
            return []

        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=mixed_search,
            render_fn=make_fake_render_fn(),
        )
        hook_scene = next(s for s in result.scenes if s.purpose_family == "hook")
        assert hook_scene.media_type == "motion_graphic"
        assert Path(hook_scene.source_asset_ids[0]).is_file()
        assert hook_scene.background_asset_id is not None  # hybrid background search (count=1) succeeded

        explanation_scene = next(s for s in result.scenes if s.purpose_family == "explanation")
        assert explanation_scene.media_type == "motion_graphic"
        assert Path(explanation_scene.source_asset_ids[0]).is_file()

        reset_scene = next(s for s in result.scenes if s.purpose_family == "reset")
        assert reset_scene.media_type == "motion_graphic"

        payoff_scene = next(s for s in result.scenes if s.purpose_family == "payoff")
        assert payoff_scene.background_asset_id is not None  # hybrid background search (count=1) succeeded

        fallback_purposes = {e["purpose"] for e in result.fallback_events}
        assert "EXPLANATION_FOOTAGE" in fallback_purposes
        assert "ATTENTION_RESET" in fallback_purposes

    def test_hybrid_background_resolution_failure_stops_the_run_no_silent_fallback(self, tmp_path):
        """The hard requirement extended to the hybrid background layer:
        if hook/proof's own background search AND cache both come up
        empty, the run must fail outright — never render a hybrid scene
        with a missing/silently-substituted background layer."""
        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_empty,
            render_fn=make_fake_render_fn(),
        )
        assert result.output_path is None
        assert result.blocked_reason is not None
        assert "hybrid background" in result.blocked_reason.lower()
        assert result.quality_gate_result.passed is False

    def test_graphic_render_failure_stops_the_run_no_silent_fallback(self, tmp_path, monkeypatch):
        """The hard requirement: if the motion graphic cannot render, the
        run must fail outright — never quietly substitute stock footage
        or proceed with a broken/missing visual."""
        import v2.finance_graphics as finance_graphics_module

        def always_fails(*args, **kwargs):
            raise finance_graphics_module.FinanceGraphicsError("simulated ffmpeg encode failure")

        monkeypatch.setattr(finance_graphics_module, "render_counter_clip", always_fails)

        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert result.output_path is None
        assert result.blocked_reason is not None
        assert "motion graphic" in result.blocked_reason.lower()
        assert result.quality_gate_result.passed is False

    def test_pilot_topic_calls_voice_provider_exactly_once_even_when_graphics_later_fail(self, tmp_path, monkeypatch):
        """Deliberate, INVERTED tradeoff from the general fail-fast rule
        below, scoped to pilot topics only: voice synthesis moved ahead
        of graphics rendering (see live_generation.py step 2's comment)
        so the REAL measured narration duration is known before any
        pilot-topic motion graphic renders — this is the actual fix for a
        real defect a validation render caught (GitHub Actions run
        29385382509): rendering a graphic against a duration estimate,
        then rescaling its assigned window a second time once real
        narration length was known, could assign a longer final window
        than what was actually rendered, and the compositor's
        trim-or-loop step then looped the clip to fill the gap — visibly
        restarting the counter animation mid-scene. A wasted real
        voice-synthesis call on the rare graphics failure is a far
        smaller cost than shipping that. Called exactly once, not zero
        and not twice."""
        import v2.finance_graphics as finance_graphics_module

        def always_fails(*args, **kwargs):
            raise finance_graphics_module.FinanceGraphicsError("simulated failure")

        monkeypatch.setattr(finance_graphics_module, "render_counter_clip", always_fails)

        voice_calls = []

        class TrackingVoiceProvider:
            def synthesize(self, script, config, output_path):
                voice_calls.append(1)
                return FakeVoiceProvider().synthesize(script, config, output_path)

        result = generate_live_video(
            channel="finance", topic=self.REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=TrackingVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=make_fake_render_fn(),
        )
        assert len(voice_calls) == 1
        assert result.output_path is None  # the run still correctly fails overall
        assert result.blocked_reason is not None

    def test_non_pilot_topic_still_never_calls_voice_provider_before_graphics_complete(self, tmp_path):
        """The original fail-fast guarantee is unchanged for every topic
        that isn't the pilot: voice synthesis still waits until after
        graphics rendering succeeds (step 7, not step 2) — confirmed via
        FAKE_TOPIC (no real graphic template, so it's neither
        has_real_finance_graphic nor a pilot topic)."""
        voice_calls = []

        class TrackingVoiceProvider:
            def synthesize(self, script, config, output_path):
                voice_calls.append(1)
                return FakeVoiceProvider().synthesize(script, config, output_path)

        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=TrackingVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        assert len(voice_calls) == 1
        assert result.output_path is not None


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestMeasureVisualVarianceRealFfmpeg:
    """Real integration tests against actual ffmpeg-generated clips — no
    fakes here, since this function's entire purpose is to measure a
    REAL rendered file. Validates the exact defect this pass fixed: a
    solid-black clip must score near zero; a clip with real visual
    change must score meaningfully higher."""

    @staticmethod
    def _make_clip(path: str, filter_name: str, extra_opts: str = "", duration: float = 3.0):
        # lavfi source syntax: filtername=opt1=val1:opt2=val2 — the FIRST
        # separator after the filter name must be "=", every subsequent
        # one ":".
        source = f"{filter_name}=duration={duration}:size=320x240:rate=10{extra_opts}"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", source, "-pix_fmt", "yuv420p", path],
            capture_output=True, timeout=60,
        )

    def test_solid_black_clip_scores_near_zero(self, tmp_path):
        path = str(tmp_path / "black.mp4")
        self._make_clip(path, "color", extra_opts=":c=black")
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance < 0.05  # matches the real confirmed-bad render's observed ceiling (0.044)

    def test_hard_scene_cut_scores_meaningfully_higher(self, tmp_path):
        """generate_video.py concatenates distinct scene clips
        (concatenate_videoclips) — a real scene boundary is a hard cut,
        not gradual motion. Two solid-color clips spliced together is a
        faithful, minimal stand-in for that."""
        path = str(tmp_path / "cut.mp4")
        red = tmp_path / "red.mp4"
        blue = tmp_path / "blue.mp4"
        self._make_clip(str(red), "color", extra_opts=":c=red", duration=1.5)
        self._make_clip(str(blue), "color", extra_opts=":c=blue", duration=1.5)
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(red), "-i", str(blue),
                "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0",
                "-pix_fmt", "yuv420p", path,
            ],
            capture_output=True, timeout=60,
        )
        variance = measure_visual_variance(path)
        assert variance is not None
        assert variance > VISUAL_VARIANCE_REJECT_BELOW * 2  # well clear of the reject threshold

    def test_missing_file_returns_none(self):
        assert measure_visual_variance("/nonexistent/path/video.mp4") is None

    def test_returned_score_is_within_valid_range(self, tmp_path):
        path = str(tmp_path / "black.mp4")
        self._make_clip(path, "color", extra_opts=":c=black")
        variance = measure_visual_variance(path)
        assert 0.0 <= variance <= 1.0


def _make_scene_for_text_presence(scene_id, media_type, background_asset_id=None, start=0.0, end=4.0):
    return SceneRecord(
        video_id="vid_1", narration_start=start, narration_end=end, purpose="proof",
        visual_subject="x", visual_action="y", media_type=media_type,
        expected_duration=end - start, transition_reason="narration beat change",
        scene_id=scene_id, background_asset_id=background_asset_id,
    )


class TestBuildFootageTextPresenceEstimates:
    """Merge-sequence/final-render-readiness mission (2026-07-25, PR #9):
    a real GitHub Actions dispatch manual review found this loop only
    ever sampled media_type == "licensed_stock" scenes, silently skipping
    every hybrid motion_graphic scene's real ATMOSPHERIC_FOOTAGE
    background layer - exactly the scene type a real Pexels "calendar
    pages turning" clip with visible multi-language day-labels was
    attached to. Extracted from generate_live_video() into a standalone
    function specifically so this wiring is directly unit-testable
    without a full render."""

    def test_licensed_stock_scene_sampled_from_composited_video(self, monkeypatch):
        import v2.live_generation as live_gen_module

        calls = []

        def fake_estimate(path, sample_times):
            calls.append((path, sample_times))
            from v2.visual_text_screening import TextPresenceEstimate
            return TextPresenceEstimate(0.8, 5, 10, True)

        monkeypatch.setattr("v2.visual_text_screening.estimate_text_presence_in_video", fake_estimate)

        scene = _make_scene_for_text_presence("scn_stock", "licensed_stock", start=2.0, end=6.0)
        estimates = _build_footage_text_presence_estimates([scene], "final_video.mp4")

        assert len(calls) == 1
        assert calls[0][0] == "final_video.mp4"  # sampled from the COMPOSITED video, not a raw clip
        assert estimates == [{"scene_id": "scn_stock", "confidence": 0.8, "requires_human_review": True}]

    def test_hybrid_motion_graphic_scene_with_background_asset_is_sampled(self, monkeypatch, tmp_path):
        """The exact real gap this mission found and fixed: a hybrid
        scene (media_type == "motion_graphic") with a real
        background_asset_id must now be sampled from its RAW footage
        file, not silently skipped."""
        import v2.live_generation as live_gen_module

        bg_path = str(tmp_path / "background_clip.mp4")
        Path(bg_path).write_bytes(b"fake mp4 bytes")

        calls = []

        def fake_estimate(path, sample_times):
            calls.append((path, sample_times))
            from v2.visual_text_screening import TextPresenceEstimate
            return TextPresenceEstimate(0.9, 6, 10, True)

        monkeypatch.setattr(live_gen_module, "_probe_duration_seconds", lambda p: 8.0)
        monkeypatch.setattr("v2.visual_text_screening.estimate_text_presence_in_video", fake_estimate)

        scene = _make_scene_for_text_presence("scn_hybrid", "motion_graphic", background_asset_id=bg_path)
        estimates = _build_footage_text_presence_estimates([scene], "final_video.mp4")

        assert len(calls) == 1
        sampled_path, sample_times = calls[0]
        assert sampled_path == bg_path  # sampled from the RAW background clip, not the composited video
        assert sample_times == [8.0 * 0.15, 8.0 * 0.5, 8.0 * 0.85]
        assert estimates == [{"scene_id": "scn_hybrid", "confidence": 0.9, "requires_human_review": True}]

    def test_motion_graphic_scene_without_background_asset_is_skipped(self, monkeypatch):
        """A pure motion-graphic scene with no real footage layer at all
        (background_asset_id=None) has nothing to sample - must not
        error or fabricate an estimate."""
        import v2.live_generation as live_gen_module

        monkeypatch.setattr(live_gen_module, "_probe_duration_seconds", lambda p: 8.0)
        scene = _make_scene_for_text_presence("scn_pure_graphic", "motion_graphic", background_asset_id=None)
        estimates = _build_footage_text_presence_estimates([scene], "final_video.mp4")
        assert estimates == []

    def test_hybrid_scene_with_unprobeable_background_is_skipped_not_fabricated(self, monkeypatch, tmp_path):
        """_probe_duration_seconds returning None (unreadable file) must
        skip that scene rather than guess a duration."""
        import v2.live_generation as live_gen_module

        monkeypatch.setattr(live_gen_module, "_probe_duration_seconds", lambda p: None)
        scene = _make_scene_for_text_presence("scn_bad_bg", "motion_graphic", background_asset_id=str(tmp_path / "bad.mp4"))
        estimates = _build_footage_text_presence_estimates([scene], "final_video.mp4")
        assert estimates == []

    def test_mixed_scene_types_all_sampled(self, monkeypatch, tmp_path):
        """A realistic scene plan (some licensed_stock, some hybrid
        motion_graphic, some pure motion_graphic) samples exactly the
        scenes that have real footage to check, regardless of which
        media_type carries it."""
        import v2.live_generation as live_gen_module

        bg_path = str(tmp_path / "bg.mp4")
        Path(bg_path).write_bytes(b"fake mp4 bytes")

        def fake_estimate(path, sample_times):
            from v2.visual_text_screening import TextPresenceEstimate
            return TextPresenceEstimate(0.1, 1, 10, False)

        monkeypatch.setattr(live_gen_module, "_probe_duration_seconds", lambda p: 5.0)
        monkeypatch.setattr("v2.visual_text_screening.estimate_text_presence_in_video", fake_estimate)

        scenes = [
            _make_scene_for_text_presence("scn_stock", "licensed_stock"),
            _make_scene_for_text_presence("scn_hybrid", "motion_graphic", background_asset_id=bg_path),
            _make_scene_for_text_presence("scn_pure", "motion_graphic", background_asset_id=None),
            _make_scene_for_text_presence("scn_brand_close", "motion_graphic", background_asset_id=None),
        ]
        estimates = _build_footage_text_presence_estimates(scenes, "final_video.mp4")
        assert {e["scene_id"] for e in estimates} == {"scn_stock", "scn_hybrid"}
