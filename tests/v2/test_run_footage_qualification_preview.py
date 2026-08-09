"""
tests/v2/test_run_footage_qualification_preview.py
Tests for scripts/run_footage_qualification_preview.py — the NDCH
Finance stop-paid-render-retry-loop mission's zero-cost real-footage-
search verification script (2026-07-26).

All footage search/download and ffmpeg calls are mocked — no real
network, no API keys, no real cost, no ffmpeg dependency required for
this suite.

Run: python -m pytest tests/v2/test_run_footage_qualification_preview.py -v
"""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
import run_footage_qualification_preview as script  # noqa: E402


def _fake_candidate(provider="pexels", page_url="https://pexels.com/video/x-1/", query="q", selected=True, local_path="/tmp/clip.mp4", rejection_reason=None):
    c = MagicMock()
    c.provider = provider
    c.page_url = page_url
    c.query = query
    c.selected = selected
    c.local_path = local_path if selected else None
    c.rejection_reason = rejection_reason
    c.needs_human_review = False
    c.review_reason = None
    return c


class TestRunFootageQualificationPreview:
    def test_calls_search_with_enforce_pre_render_qualification(self, tmp_path):
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_1"
        fake_scene.purpose = "HOOK_HYBRID"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": ["calendar pages"], "exclusions": ["debtor"]}

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]), \
             patch.object(script.fetch_footage, "search_footage_with_provenance", return_value=[_fake_candidate()]) as mock_search, \
             patch.object(script, "_extract_middle_frame"):
            report = script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        mock_search.assert_called_once()
        assert mock_search.call_args.kwargs["enforce_pre_render_qualification"] is True
        assert mock_search.call_args.kwargs["exclusions"] == ["debtor"]
        assert report["provider_cost_usd"] == 0.0

    def test_passes_storage_channel_role_topic_id_for_pool_lookup(self, tmp_path):
        """Production-throughput fix (2026-08-07): the real-provider
        verification of the durable approved-asset pool depends on this
        script actually passing storage/channel/role/topic_id through —
        otherwise search_footage_with_provenance() has nothing to key a
        pool lookup on and always falls straight to a live search."""
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_1"
        fake_scene.purpose = "HOOK_HYBRID"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": ["calendar pages"]}

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]), \
             patch.object(script.fetch_footage, "search_footage_with_provenance", return_value=[_fake_candidate()]) as mock_search, \
             patch.object(script, "_extract_middle_frame"):
            script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        kwargs = mock_search.call_args.kwargs
        assert kwargs["channel"] == "finance"
        assert kwargs["role"] == "HOOK_HYBRID"
        assert kwargs["topic_id"] == "calc_mortgage_amortization"
        assert kwargs["storage"] is not None

    def test_pool_degraded_flag_reported_when_redis_unavailable(self, tmp_path, monkeypatch):
        """No UPSTASH_* creds in this test process -> get_storage_adapter()
        raises StorageError -> the script must fall back to a local
        adapter and say so explicitly (never silently pretend the durable
        pool is in use when it isn't)."""
        monkeypatch.delenv("UPSTASH_REDIS_REST_URL", raising=False)
        monkeypatch.delenv("UPSTASH_REDIS_REST_TOKEN", raising=False)
        monkeypatch.setenv("STORAGE_BACKEND", "redis")

        with patch.object(script, "build_live_scene_plan", return_value=[]):
            report = script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        assert report["asset_pool_degraded"] is True

    def test_scene_without_search_queries_is_skipped_not_errored(self, tmp_path):
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_brand_close"
        fake_scene.purpose = "BRAND_CLOSE"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": None}

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]):
            report = script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        assert report["scenes_checked"] == 1
        assert report["scenes"][0]["skipped_reason"] == "no search_queries (not footage-eligible)"

    def test_denylisted_candidate_is_not_selected_and_reported(self, tmp_path):
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_hook"
        fake_scene.purpose = "HOOK_HYBRID"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": ["calendar pages"]}

        rejected_candidate = _fake_candidate(
            selected=False, local_path=None,
            rejection_reason="denylisted asset pexels:35332817 — previously confirmed to show real on-screen text/branding",
        )

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]), \
             patch.object(script.fetch_footage, "search_footage_with_provenance", return_value=[rejected_candidate]):
            report = script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        scene_report = report["scenes"][0]
        assert scene_report["selected_local_path"] is None
        assert "denylisted" in scene_report["candidates"][0]["rejection_reason"]

    def test_selected_candidate_gets_a_frame_extracted(self, tmp_path):
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_hook"
        fake_scene.purpose = "HOOK_HYBRID"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": ["clean office"]}

        approved_candidate = _fake_candidate(selected=True, local_path="/tmp/approved_clip.mp4")

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]), \
             patch.object(script.fetch_footage, "search_footage_with_provenance", return_value=[approved_candidate]), \
             patch.object(script, "_extract_middle_frame") as mock_extract:
            report = script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        mock_extract.assert_called_once()
        assert mock_extract.call_args[0][0] == "/tmp/approved_clip.mp4"
        assert report["scenes"][0]["extracted_frame"] == "scn_hook_frame.png"

    def test_report_is_written_to_disk(self, tmp_path):
        fake_scene = MagicMock()
        fake_scene.scene_id = "scn_1"
        fake_scene.purpose = "HOOK_HYBRID"
        fake_scene.media_type = "motion_graphic"
        fake_scene.visual_source_strategy = {"search_queries": ["q"]}

        with patch.object(script, "build_live_scene_plan", return_value=[fake_scene]), \
             patch.object(script.fetch_footage, "search_footage_with_provenance", return_value=[]):
            script.run_footage_qualification_preview("calc_mortgage_amortization", "mortgage topic", tmp_path)

        report_path = tmp_path / "footage_qualification_report.json"
        assert report_path.is_file()
        saved = json.loads(report_path.read_text(encoding="utf-8"))
        assert saved["topic_id"] == "calc_mortgage_amortization"

    def test_cost_is_always_zero_no_openai_or_elevenlabs_import(self):
        """This script must never import an OpenAI/ElevenLabs client -
        the whole point is that it costs nothing. Checked against actual
        import statements, not just any mention of the word (this
        module's own docstring explains why they're absent)."""
        import ast

        source = Path(script.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_names.add(node.module)
        assert not any("openai" in name.lower() for name in imported_names)
        assert not any("elevenlabs" in name.lower() for name in imported_names)
