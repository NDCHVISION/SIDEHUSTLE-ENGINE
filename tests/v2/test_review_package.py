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
    fake_search_footage_selected,
    make_fake_render_fn,
)

REAL_COMPOUND_TOPIC = {
    "topic_id": "compound_100mo_20yr", "cluster": "finance.compound_interest",
    "text": "what $100/month becomes after 20 years at 7%", "format_id": "finance.math_behind",
    "hook": "Most people think $100/month is too small to matter. Here's the actual number after 20 years.",
}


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

    def test_visual_sourcing_report_json_file_written_standalone(self, tmp_path):
        """docs/v2/VISUAL_SOURCING_POLICY.md requires a standalone JSON file,
        not just the embedded manifest['visual_sourcing_report'] key — a
        reviewer should be able to open this file directly without parsing
        the full manifest."""
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        written = json.loads((package_dir / "visual_sourcing_report.json").read_text())
        assert written == manifest["visual_sourcing_report"]
        assert "fallback_events" in written
        assert "footage_candidates" in written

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


class TestVisualSourcingReportInManifest:
    """docs/v2/VISUAL_SOURCING_POLICY.md: the manifest must carry a real
    visual sourcing report — every footage candidate considered (selected
    and rejected), with real provenance, plus per-scene Director strategy
    and any fallback events. Built from generate_live_video()'s actual
    footage_search_report/fallback_events, never fabricated."""

    def _make_hybrid_result(self, tmp_path, search_fn):
        return generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path / "gen"),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=search_fn,
            render_fn=make_fake_render_fn(),
        )

    @staticmethod
    def _mixed_search(primary_content_result_fn):
        """count==1 calls are hook/proof's own hybrid BACKGROUND search
        (always satisfied with a real selected candidate, since a hybrid
        scene's background-resolution failure fails the whole run outright
        — a different failure mode covered elsewhere, not what these
        fallback/rejection-focused tests are about); count==2 calls are
        reset/explanation's PRIMARY content search, driven by
        primary_content_result_fn so each test controls that behavior."""
        def _search(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            if count == 1:
                return fake_search_footage_selected()(keywords, count, topic, orientation, exclusions)
            return primary_content_result_fn(keywords, count, topic, orientation, exclusions, include_topic_as_query)
        return _search

    def test_scene_plan_includes_visual_source_strategy(self, tmp_path):
        result = self._make_hybrid_result(tmp_path, fake_search_footage_selected())
        manifest = build_review_package(result, str(tmp_path / "packages"))
        # Editorial direction (creative-refinement pass): the hook beat is
        # now the code-generated numeric reveal, not free footage — see
        # visual_director.py's dedicated hook branch. Pilot scenes carry a
        # fine editorial `purpose` label ("HOOK_HYBRID" etc.) plus the
        # coarse `purpose_family` load-bearing code branches on.
        hook_scene = next(s for s in manifest["scene_plan"] if s["purpose_family"] == "hook")
        assert hook_scene["visual_source_strategy"]["primary_source"] == "motion_graphics"
        assert hook_scene["visual_source_strategy"]["secondary_source"] is None
        proof_scene = next(s for s in manifest["scene_plan"] if s["purpose_family"] == "proof")
        assert proof_scene["visual_source_strategy"]["primary_source"] == "motion_graphics"
        explanation_scene = next(s for s in manifest["scene_plan"] if s["purpose_family"] == "explanation")
        assert explanation_scene["visual_source_strategy"]["primary_source"] == "free_footage"
        assert explanation_scene["visual_source_strategy"]["secondary_source"] == "motion_graphics"

    def test_selected_footage_candidates_appear_with_real_provenance(self, tmp_path):
        result = self._make_hybrid_result(tmp_path, fake_search_footage_selected())
        manifest = build_review_package(result, str(tmp_path / "packages"))
        candidates = manifest["visual_sourcing_report"]["footage_candidates"]
        selected = [c for c in candidates if c["selected"]]
        assert len(selected) == 5  # hook bg + proof bg + payoff bg + reset + explanation
        for c in selected:
            assert c["provider"] == "pexels"
            assert c["download_url"]
            assert c["page_url"]
            assert c["license"]
            assert c["query"]

    def test_fallback_events_appear_in_manifest_when_footage_search_empty(self, tmp_path):
        result = self._make_hybrid_result(tmp_path, self._mixed_search(lambda *a: []))
        manifest = build_review_package(result, str(tmp_path / "packages"))
        events = manifest["visual_sourcing_report"]["fallback_events"]
        assert len(events) == 2  # reset + explanation — the two primary-content footage scenes
        purposes = {event["purpose"] for event in events}
        assert purposes == {"ATTENTION_RESET", "EXPLANATION_FOOTAGE"}
        for event in events:
            assert event["fallback_used"] == "motion_graphics"

    def test_rejected_candidates_have_a_reason(self, tmp_path):
        def search_with_rejection(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True, **kwargs):
            import fetch_footage as _ff
            return [_ff.FootageCandidate(
                provider="pixabay", download_url="https://example.com/rejected.mp4",
                page_url="https://example.com/rejected", license="Test License",
                query=keywords[0] if keywords else "", selected=False,
                rejection_reason="matched excluded term 'crypto'",
            )]

        result = self._make_hybrid_result(tmp_path, self._mixed_search(search_with_rejection))
        manifest = build_review_package(result, str(tmp_path / "packages"))
        candidates = manifest["visual_sourcing_report"]["footage_candidates"]
        rejected = [c for c in candidates if not c["selected"]]
        assert len(rejected) == 2  # reset + explanation
        for c in rejected:
            assert c["rejection_reason"]

    def test_visual_sourcing_report_markdown_file_written(self, tmp_path):
        result = self._make_hybrid_result(tmp_path, fake_search_footage_selected())
        build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        report_path = package_dir / "visual_sourcing_report.md"
        assert report_path.is_file()
        content = report_path.read_text()
        assert "Selected assets" in content
        assert "Rejected assets" in content
        assert "pexels" in content.lower()

    def test_markdown_report_lists_fallback_events_when_present(self, tmp_path):
        result = self._make_hybrid_result(tmp_path, self._mixed_search(lambda *a: []))
        build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        content = (package_dir / "visual_sourcing_report.md").read_text()
        assert "Fallbacks used" in content
        assert "motion_graphics" in content

    def test_background_asset_provenance_appears_in_manifest_for_hybrid_scenes(self, tmp_path):
        """User-mandated constraint C: reuse count and last-used date for
        each hybrid scene's background asset, real values pulled from the
        actual AssetRecord used during generation."""
        result = self._make_hybrid_result(tmp_path, fake_search_footage_selected())
        manifest = build_review_package(result, str(tmp_path / "packages"))
        provenance = manifest["visual_sourcing_report"]["background_asset_provenance"]
        hook_scene = next(s for s in manifest["scene_plan"] if s["purpose_family"] == "hook")
        proof_scene = next(s for s in manifest["scene_plan"] if s["purpose_family"] == "proof")
        assert hook_scene["scene_id"] in provenance
        assert proof_scene["scene_id"] in provenance
        for entry in provenance.values():
            assert entry["reused"] is False  # first time this archetype is ever seen in this fresh tmp_path cache
            assert entry["use_count"] == 1
            assert entry["last_used_at"]
        # Constraint A: hook and proof never resolve to the identical
        # background file (distinct footage here, since fake_search_footage_
        # selected() writes distinct bytes per call).
        assert hook_scene["background_asset_id"] != proof_scene["background_asset_id"]

    def test_no_stock_footage_topic_has_empty_sourcing_report(self, tmp_path):
        """A topic with no real graphic template never touches the
        Director's footage-with-fallback path, so its sourcing report is
        legitimately empty — not an error."""
        result = make_result(tmp_path)  # FAKE_TOPIC has no real graphic template
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["visual_sourcing_report"]["footage_candidates"] == []
        assert manifest["visual_sourcing_report"]["fallback_events"] == []


class TestSceneFulfillmentReportGenerated:
    """youtube/v2/compositor.py's analyze_scene_fulfillment() output —
    only populated for the use_scene_aware_compositor=True path, mirroring
    visual_sourcing_report's "empty, not an error" pattern for the legacy
    render_fn path."""

    def _make_compositor_result(self, tmp_path, all_pass=True):
        from v2.compositor import CompositorResult, SceneFulfillmentResult

        def compositor_fn(scenes, voice_path, script_text, output_path, **kwargs):
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_path).write_bytes(b"fake mp4 bytes")
            return CompositorResult(
                output_path=output_path, total_duration=32.0, scenes=scenes,
                duration_adjustments=[{"scene_id": "s1", "purpose": "hook", "adjustment": "looped_to_fill_scene_duration"}],
                caption_layout_report={"total_chunks": 3, "rendered_chunks": 3, "chunks": []},
            )

        def fulfillment_fn(video_path, scenes):
            return [
                SceneFulfillmentResult(
                    scene_id=s.scene_id, purpose=s.purpose, expected_asset=s.asset_path,
                    expected_start=s.start_time, expected_end=s.end_time,
                    detected=all_pass, similarity_score=0.9, variance_score=0.05,
                    fallback_used=False, passed=all_pass,
                    failure_reason=None if all_pass else "simulated failure",
                )
                for s in scenes
            ]

        return generate_live_video(
            channel="finance", topic=REAL_COMPOUND_TOPIC, output_dir=str(tmp_path / "gen"),
            script_provider=FakeScriptProvider(title="A complete real Finance title"),
            voice_provider=FakeVoiceProvider(),
            fetch_footage_fn=fake_fetch_footage, search_footage_fn=fake_search_footage_selected(),
            compositor_fn=compositor_fn, scene_fulfillment_fn=fulfillment_fn,
            use_scene_aware_compositor=True,
        )

    def test_manifest_includes_scene_fulfillment_report(self, tmp_path):
        result = self._make_compositor_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["scene_fulfillment_report"]["all_required_scenes_passed"] is True
        assert len(manifest["scene_fulfillment_report"]["results"]) == 6

    def test_failed_scene_reflected_in_all_required_scenes_passed(self, tmp_path):
        result = self._make_compositor_result(tmp_path, all_pass=False)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["scene_fulfillment_report"]["all_required_scenes_passed"] is False

    def test_scene_fulfillment_report_json_file_written(self, tmp_path):
        result = self._make_compositor_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        written = json.loads((package_dir / "scene_fulfillment_report.json").read_text())
        assert written == manifest["scene_fulfillment_report"]
        assert "results" in written

    def test_caption_layout_report_json_file_written_when_present(self, tmp_path):
        result = self._make_compositor_result(tmp_path)
        build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        written = json.loads((package_dir / "caption_layout_report.json").read_text())
        assert written["total_chunks"] == 3

    def test_legacy_render_fn_path_has_no_caption_layout_report_file(self, tmp_path):
        result = make_result(tmp_path)  # legacy render_fn path, no compositor
        build_review_package(result, str(tmp_path / "packages"))
        package_dir = tmp_path / "packages" / result.video.video_id
        assert not (package_dir / "caption_layout_report.json").exists()

    def test_legacy_render_fn_path_still_writes_empty_scene_fulfillment_report(self, tmp_path):
        result = make_result(tmp_path)
        manifest = build_review_package(result, str(tmp_path / "packages"))
        assert manifest["scene_fulfillment_report"]["results"] == []
        assert manifest["scene_fulfillment_report"]["all_required_scenes_passed"] is None
