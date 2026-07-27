"""
tests/v2/test_live_generation_compositor.py
Tests for youtube/v2/live_generation.py's use_scene_aware_compositor=True
path — the opt-in wiring to youtube/v2/compositor.py, built to fix the
confirmed defect where a required scene's asset (in the validated case,
the real Finance counter graphic) could be silently trimmed out of the
final video by youtube/generate_video.py's flat-list concatenation.

Kept separate from tests/v2/test_live_generation.py (which is explicitly
designed to need no real ffmpeg/moviepy calls) — most tests here inject
fake compositor_fn/scene_fulfillment_fn for speed; the few marked
real-ffmpeg tests are skipped when ffmpeg is unavailable, same pattern as
tests/v2/test_finance_graphics.py.

Run: python -m pytest tests/v2/test_live_generation_compositor.py -v
"""

import shutil
import subprocess
from pathlib import Path

import pytest
from v2.compositor import CompositorError, CompositorResult, RenderScene, SceneFulfillmentResult
from v2.live_generation import generate_live_video

from test_live_generation import (
    FakeScriptProvider,
    FakeVoiceProvider,
    fake_fetch_footage,
    fake_search_footage_selected,
)

_HAS_FFMPEG = shutil.which("ffmpeg") is not None

REAL_COMPOUND_TOPIC = {
    "topic_id": "compound_100mo_20yr", "cluster": "finance.compound_interest",
    "text": "what $100/month becomes after 20 years at 7%", "format_id": "finance.math_behind",
    "hook": "Most people think $100/month is too small to matter. Here's the actual number after 20 years.",
}


def make_fake_compositor_fn(should_succeed=True):
    def _compositor(scenes, voice_path, script_text, output_path, **kwargs):
        if not should_succeed:
            raise CompositorError("simulated compositor failure")
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake mp4 bytes")
        return CompositorResult(
            output_path=output_path, total_duration=32.0, scenes=scenes,
            duration_adjustments=[], caption_layout_report={"total_chunks": 3, "rendered_chunks": 3, "chunks": []},
        )
    return _compositor


def make_fake_fulfillment_fn(all_pass=True):
    def _fulfillment(video_path, scenes):
        return [
            SceneFulfillmentResult(
                scene_id=s.scene_id, purpose=s.purpose, expected_asset=s.asset_path,
                expected_start=s.start_time, expected_end=s.end_time,
                detected=all_pass, similarity_score=0.9 if all_pass else 0.1,
                variance_score=0.05, fallback_used=False, passed=all_pass,
                failure_reason=None if all_pass else "simulated: rendered content does not resemble asset",
            )
            for s in scenes
        ]
    return _fulfillment


class TestCompositorPathIsOptIn:
    def test_default_still_uses_legacy_render_fn(self, tmp_path):
        """use_scene_aware_compositor defaults to False — every existing
        render_fn-based caller/test is completely unaffected."""
        from test_live_generation import make_fake_render_fn

        called = {"render_fn": False, "compositor_fn": False}

        def tracking_render_fn(**kwargs):
            called["render_fn"] = True
            return make_fake_render_fn()(**kwargs)

        def tracking_compositor_fn(**kwargs):
            called["compositor_fn"] = True
            return make_fake_compositor_fn()(**kwargs)

        generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=tracking_render_fn, compositor_fn=tracking_compositor_fn,
        )
        assert called["render_fn"] is True
        assert called["compositor_fn"] is False


class TestCompositorPathWiring:
    def test_use_scene_aware_compositor_calls_compositor_fn_not_render_fn(self, tmp_path):
        from test_live_generation import make_fake_render_fn

        called = {"render_fn": False, "compositor_fn": False}

        def tracking_render_fn(**kwargs):
            called["render_fn"] = True
            return make_fake_render_fn()(**kwargs)

        def tracking_compositor_fn(**kwargs):
            called["compositor_fn"] = True
            return make_fake_compositor_fn()(**kwargs)

        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            render_fn=tracking_render_fn, compositor_fn=tracking_compositor_fn,
            scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert called["compositor_fn"] is True
        assert called["render_fn"] is False
        assert result.output_path is not None

    def test_scene_fulfillment_results_flow_into_the_result(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert len(result.scene_fulfillment_results) == 6
        assert all(r.passed for r in result.scene_fulfillment_results)

    def test_compositor_report_flows_into_the_result(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert result.compositor_report is not None
        assert "caption_layout_report" in result.compositor_report


class TestMotionGraphicToStockSubstitutionRequiresReview:
    """When scene-fulfillment analysis reports a required scene failed
    (e.g. a motion-graphic scene's window shows something else), the
    Quality Gate must reject and require human review — never silently
    approve because other checks (aggregate variance, output_file_valid)
    still pass."""

    def test_failed_proof_scene_fulfillment_forces_pending_review_upload_status(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(all_pass=False),
            use_scene_aware_compositor=True,
        )
        assert result.quality_gate_result.passed is False
        assert result.quality_gate_result.requires_human_review is True
        assert result.video.upload_status == "pending_review"
        assert any(c.name == "scene_fulfillment" for c in result.quality_gate_result.failed_checks)


class TestCompositorRenderFailureHandledLikeAnyRenderFailure:
    def test_compositor_error_sets_blocked_reason_never_silently_approved(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(should_succeed=False),
            use_scene_aware_compositor=True,
        )
        assert result.output_path is None
        assert result.blocked_reason is not None
        assert result.quality_gate_result.passed is False


class TestElevenLabsProvenanceRemainsCorrectWithCompositor:
    def test_voice_provenance_unaffected_by_which_render_path_is_used(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert result.voice_provenance["preferred_provider"] == "elevenlabs"
        assert result.voice_provenance["attempted_providers"] == ["gtts"]
        assert result.voice_provenance["selected_provider"] == "gtts"
        assert result.voice_provenance["fallback_reason"] == "missing_voice_id"


class TestReferralAndAffiliateStatusAbsentWithCompositor:
    def test_monetization_mode_unaffected_by_compositor_path(self, tmp_path):
        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert result.video.monetization_mode == "growth_priority"


class TestSearchFootageCalledWithoutRawTopicInCompositorPath:
    def test_include_topic_as_query_false_is_passed_to_search_footage_fn(self, tmp_path):
        captured_kwargs = {}

        def spying_search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            captured_kwargs["include_topic_as_query"] = include_topic_as_query
            captured_kwargs["keywords"] = keywords
            return []

        generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=spying_search,
            compositor_fn=make_fake_compositor_fn(), scene_fulfillment_fn=make_fake_fulfillment_fn(),
            use_scene_aware_compositor=True,
        )
        assert captured_kwargs["include_topic_as_query"] is False
        assert REAL_COMPOUND_TOPIC["text"] not in captured_kwargs["keywords"]


@pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")
class TestRealEndToEndCompositorPipeline:
    """The one real, non-mocked confirmation: script -> voice -> Director
    search (real candidates returned, including the hybrid hook/proof
    background layers, which fail the whole run outright if unmet) ->
    real compositor render -> real scene-fulfillment analysis -> Quality
    Gate, using actual ffmpeg/moviepy the whole way through."""

    def _make_real_background_search_fn(self, tmp_path):
        """Unlike fake_search_footage_selected() (which writes plain
        placeholder bytes with an .mp4 extension — fine for tests that
        never actually decode the file), this REAL end-to-end test routes
        hook/proof's hybrid background straight through the real
        compositor's moviepy VideoFileClip loader, which needs an
        actually-decodable clip. Writes a real, tiny ffmpeg-generated
        solid-color clip per call."""
        call_count = {"n": 0}

        def _search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            call_count["n"] += 1
            path = tmp_path / f"real_bg_{call_count['n']}.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x224466:s=320x568:d=2",
                 "-pix_fmt", "yuv420p", str(path)],
                capture_output=True, check=True,
            )
            import fetch_footage as _ff
            return [_ff.FootageCandidate(
                provider="pexels", download_url="https://example.com/clip.mp4",
                page_url="https://example.com/page", license="Test License",
                query=keywords[0] if keywords else "", selected=True, local_path=str(path),
            )]
        return _search

    def test_full_real_pipeline_produces_a_video_with_all_scenes_confirmed(self, tmp_path):
        class RealAudioVoiceProvider:
            def synthesize(self, script, config, output_path):
                from v2.providers import AudioResult, GenerationLog
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "33", output_path],
                    capture_output=True, check=True,
                )
                return AudioResult(
                    output_path=output_path, provider_used="gtts",
                    log=GenerationLog(provider="gtts", model="gtts", prompt_version="n/a", temperature=None, retry_count=0, latency_seconds=0.5, cost_usd=0.0, succeeded=True),
                    preferred_provider="elevenlabs", attempted_providers=["gtts"], fallback_reason="missing_voice_id",
                )

        result = generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=RealAudioVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=self._make_real_background_search_fn(tmp_path),
            use_scene_aware_compositor=True,
        )

        assert result.output_path is not None
        assert Path(result.output_path).is_file()
        assert result.quality_gate_result.passed is True
        assert len(result.scene_fulfillment_results) == 6
        assert all(r.passed for r in result.scene_fulfillment_results)
        proof = next(r for r in result.scene_fulfillment_results if "PROOF" in r.purpose.upper())
        assert proof.detected is True
