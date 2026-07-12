"""
tests/v2/test_review_package.py
Tests for youtube/v2/review_package.py (Phase 14, human review packages).

Run: python -m pytest tests/v2/test_review_package.py -v
"""

import json
from pathlib import Path

import pytest
from v2.live_generation import generate_live_video
from v2.review_package import ReviewPackageError, build_review_package

from test_live_generation import (
    FAKE_TECH_TOPIC,
    FAKE_TOPIC,
    FakeScriptProvider,
    FakeVoiceProvider,
    fake_fetch_footage,
    make_fake_render_fn,
)


def make_result(tmp_path, channel="finance", topic=None, title="A complete real title", render_ok=True):
    return generate_live_video(
        channel=channel, topic=topic or FAKE_TOPIC, output_dir=str(tmp_path / "gen"),
        script_provider=FakeScriptProvider(title=title), voice_provider=FakeVoiceProvider(),
        fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(should_succeed=render_ok),
    )


class TestBuildReviewPackage:
    def test_writes_manifest_and_video_file(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))

        package_dir = tmp_path / "packages" / result.video.video_id
        assert (package_dir / "manifest.json").is_file()
        assert (package_dir / "rendered_video.mp4").is_file()
        assert manifest["video_file_included"] is True

    def test_manifest_includes_quality_gate_results(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert "quality_gate" in manifest
        assert "passed" in manifest["quality_gate"]
        assert "failed_checks" in manifest["quality_gate"]

    def test_manifest_includes_cost_breakdown(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["cost"]["script_usd"] == 0.015
        assert manifest["cost"]["total_usd"] == pytest.approx(0.015)

    def test_manifest_includes_affiliate_and_referral_status(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["affiliate_status"] == "disabled"
        assert manifest["referral_link_status"] == "absent"
        assert manifest["monetization_mode"] == "growth_priority"

    def test_manifest_never_claims_uploaded(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["upload_status"] != "uploaded"

    def test_failed_render_produces_manifest_without_video_file(self, tmp_path):
        result = make_result(tmp_path, render_ok=False)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["video_file_included"] is False
        assert manifest["blocked_reason"] is not None
        package_dir = tmp_path / "packages" / result.video.video_id
        assert not (package_dir / "rendered_video.mp4").exists()

    def test_secret_in_render_error_is_redacted_in_manifest(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-leak-into-manifest")

        def leaky_render(footage_paths, voice_path, script, channel_config, output_path, video_format="short"):
            raise RuntimeError("failed with key sk-should-not-leak-into-manifest")

        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path / "gen"),
            script_provider=FakeScriptProvider(), voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=leaky_render,
        )
        manifest = build_review_package(result, str(tmp_path / "packages"))
        manifest_text = json.dumps(manifest)
        assert "sk-should-not-leak-into-manifest" not in manifest_text

        package_dir = tmp_path / "packages" / result.video.video_id
        written = (package_dir / "manifest.json").read_text()
        assert "sk-should-not-leak-into-manifest" not in written

    def test_tech_screen_recording_used_reported_as_boolean_not_path(self, tmp_path):
        """The manifest should say whether a real recording was used, not
        leak the local filesystem path it lives at."""
        result = make_result(tmp_path, channel="tech", topic=FAKE_TECH_TOPIC, title="A real tech title")
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert isinstance(manifest["tech_screen_recording_used"], bool)

    def test_scene_plan_included_in_manifest(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert len(manifest["scene_plan"]) == len(result.scenes)
        assert all("media_type" in s for s in manifest["scene_plan"])

    def test_title_and_description_file_written(self, tmp_path):
        result = make_result(tmp_path, title="A specific test title")
        build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        content = (package_dir / "title_and_description.txt").read_text()
        assert "A specific test title" in content

    def test_manifest_includes_voice_provenance_no_silent_substitution(self, tmp_path):
        """The exact transparency the user asked for: no silent
        substitution when ElevenLabs isn't used — the manifest must say
        what was preferred, what was actually attempted, what was
        selected, and why they differ."""
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["voice"]["preferred_provider"] == "elevenlabs"
        assert manifest["voice"]["attempted_providers"] == ["gtts"]
        assert manifest["voice"]["selected_provider"] == "gtts"
        assert manifest["voice"]["fallback_reason"] == "missing_voice_id"

    def test_voice_provenance_reflects_elevenlabs_call_failure_not_hidden(self, tmp_path):
        from v2.providers import AudioResult, GenerationLog

        class FailedElevenLabsVoiceProvider:
            def synthesize(self, script, config, output_path):
                Path(output_path).parent.mkdir(parents=True, exist_ok=True)
                Path(output_path).write_bytes(b"fake gtts bytes")
                return AudioResult(
                    output_path=output_path, provider_used="gtts",
                    log=GenerationLog(provider="gtts", model="gtts", prompt_version="n/a", temperature=None, retry_count=0, latency_seconds=0.5, cost_usd=0.0, succeeded=True),
                    preferred_provider="elevenlabs", attempted_providers=["elevenlabs", "gtts"],
                    fallback_reason="elevenlabs_call_failed:simulated 500 error",
                )

        result = generate_live_video(
            channel="finance", topic=FAKE_TOPIC, output_dir=str(tmp_path / "gen"),
            script_provider=FakeScriptProvider(), voice_provider=FailedElevenLabsVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, render_fn=make_fake_render_fn(),
        )
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["voice"]["attempted_providers"] == ["elevenlabs", "gtts"]
        assert manifest["voice"]["fallback_reason"].startswith("elevenlabs_call_failed")
