"""
tests/v2/test_fetch_footage_provenance.py
Tests for youtube/fetch_footage.py's search_footage_with_provenance() —
the additive, provenance-tracking search added for
youtube/v2/visual_director.py's Director path. fetch_footage() and its
private _search_pexels()/_search_pixabay() helpers are untouched and not
exercised here — this file proves the NEW function's behavior only.

All HTTP calls are mocked (unittest.mock.patch on requests.get) — no real
network access, no API keys required.

Run: python -m pytest tests/v2/test_fetch_footage_provenance.py -v
"""

from unittest.mock import MagicMock, patch

import fetch_footage


def make_pexels_response(video_id=1, url="https://videos.pexels.com/clip1.mp4", page_url="https://pexels.com/video/1"):
    return {
        "videos": [
            {
                "id": video_id, "url": page_url,
                "video_files": [{"link": url, "width": 1080, "height": 1920}],
            }
        ]
    }


def make_pixabay_response(video_id=1, url="https://pixabay.com/clip1.mp4", page_url="https://pixabay.com/videos/1", tags="nature, growth"):
    return {
        "hits": [
            {"id": video_id, "pageURL": page_url, "tags": tags, "videos": {"medium": {"url": url}}}
        ]
    }


class TestSearchFootageWithProvenancePexelsFirst:
    def test_pexels_result_used_when_available(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        monkeypatch.setenv("PIXABAY_API_KEY", "fake-key")

        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        selected = [c for c in candidates if c.selected]
        assert len(selected) == 1
        assert selected[0].provider == "pexels"
        assert selected[0].license == fetch_footage.PEXELS_LICENSE

    def test_falls_back_to_pixabay_when_pexels_empty(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        monkeypatch.setenv("PIXABAY_API_KEY", "fake-key")

        empty_resp = MagicMock()
        empty_resp.json.return_value = {"videos": []}
        empty_resp.raise_for_status = lambda: None

        pixabay_resp = MagicMock()
        pixabay_resp.json.return_value = make_pixabay_response()
        pixabay_resp.raise_for_status = lambda: None

        def fake_get(url, **kwargs):
            return empty_resp if "pexels" in url else pixabay_resp

        with patch("fetch_footage.requests.get", side_effect=fake_get), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        selected = [c for c in candidates if c.selected]
        assert len(selected) == 1
        assert selected[0].provider == "pixabay"
        assert selected[0].license == fetch_footage.PIXABAY_LICENSE


class TestReportsWhichProviderSuppliedEachAsset:
    def test_selected_candidate_reports_real_provenance_fields(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")

        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(page_url="https://pexels.com/video/42")
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        selected = candidates[0]
        assert selected.page_url == "https://pexels.com/video/42"
        assert selected.query == "growth"
        assert selected.local_path == "/tmp/clip.mp4"


class TestExclusionFiltering:
    def test_candidate_matching_excluded_query_term_is_rejected_not_selected(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")

        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["crypto trading floor"], count=1, topic="crypto trading floor",
                exclusions=["trading floor"],
            )

        assert all(not c.selected for c in candidates)
        assert candidates[0].rejection_reason is not None
        assert "trading floor" in candidates[0].rejection_reason

    def test_pixabay_tags_checked_against_exclusions(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "")
        monkeypatch.setenv("PIXABAY_API_KEY", "fake-key")

        pixabay_resp = MagicMock()
        pixabay_resp.json.return_value = make_pixabay_response(tags="luxury car, wealth")
        pixabay_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=pixabay_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["wealth"], count=1, topic="wealth", exclusions=["luxury car"],
            )

        assert all(not c.selected for c in candidates)
        assert "luxury car" in candidates[0].rejection_reason

    def test_non_excluded_candidate_still_gets_selected(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")

        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["time lapse growth"], count=1, topic="time lapse growth",
                exclusions=["luxury car", "crypto"],
            )

        assert any(c.selected for c in candidates)

    def test_empty_exclusions_rejects_nothing(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        assert candidates[0].rejection_reason is None


class TestRejectedCandidatesAreReportedNotDiscarded:
    def test_rejected_candidates_still_appear_in_the_returned_list(self, monkeypatch):
        """The report must show what was rejected and why — not just what
        was selected."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["crypto"], count=1, topic="crypto", exclusions=["crypto"],
            )

        assert len(candidates) == 1
        assert candidates[0].selected is False
        assert candidates[0].rejection_reason is not None


class TestRawTopicSearchDisabledInV2:
    """Direct fix for the confirmed defect: the raw topic string "what
    $100/month becomes after 20 years at 7%" returned a generic, low-
    quality "dollar bill" clip containing a baked-in "DEBTOR" meme graphic
    — a clip the Director's own curated queries would never have searched
    for. include_topic_as_query=False is the V2 live-mode opt-out;
    legacy/default behavior (True) is unchanged."""

    def test_topic_text_is_not_searched_when_include_topic_as_query_is_false(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        queried_terms = []

        def fake_get(url, params=None, **kwargs):
            queried_terms.append(params.get("query"))
            return mock_resp

        with patch("fetch_footage.requests.get", side_effect=fake_get), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            fetch_footage.search_footage_with_provenance(
                ["time lapse growth"], count=1,
                topic="what $100/month becomes after 20 years at 7%",
                include_topic_as_query=False,
            )

        assert "what $100/month becomes after 20 years at 7%" not in queried_terms
        assert "time lapse growth" in queried_terms

    def test_topic_text_is_still_searched_by_default_legacy_behavior_unchanged(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        queried_terms = []

        def fake_get(url, params=None, **kwargs):
            queried_terms.append(params.get("query"))
            return mock_resp

        with patch("fetch_footage.requests.get", side_effect=fake_get), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            fetch_footage.search_footage_with_provenance(
                ["time lapse growth"], count=5, topic="the raw topic phrase",
            )

        assert "the raw topic phrase" in queried_terms


class TestLowResolutionRejection:
    def test_candidate_below_resolution_floor_is_rejected(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        low_res_resp = MagicMock()
        low_res_resp.json.return_value = {
            "videos": [{"id": 1, "url": "https://pexels.com/video/1",
                        "video_files": [{"link": "https://videos.pexels.com/clip.mp4", "width": 480, "height": 640}]}]
        }
        low_res_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=low_res_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        assert all(not c.selected for c in candidates)
        assert "resolution" in candidates[0].rejection_reason

    def test_candidate_at_or_above_resolution_floor_is_not_rejected_for_resolution(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()  # 1080x1920 in fixture
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        assert candidates[0].selected is True


class TestGenericContentReviewHeuristic:
    """Soft flag only, never a rejection — the confirmed 'DEBTOR' clip's
    Pexels page_url slug ('.../vertical-cutout-video-of-a-dollar-bill-
    5849606/') is exactly the kind of real, provider-supplied text this
    heuristic checks."""

    def test_page_url_slug_matching_a_review_term_is_flagged_not_rejected(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            page_url="https://www.pexels.com/video/vertical-cutout-video-of-a-dollar-bill-5849606/"
        )
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["dollar"], count=1, topic="dollar")

        assert candidates[0].selected is True  # soft flag, not a rejection
        assert candidates[0].needs_human_review is True
        assert candidates[0].review_reason is not None

    def test_clean_candidate_is_not_flagged_for_review(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(page_url="https://www.pexels.com/video/clouds-time-lapse-11106485/")
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["clouds"], count=1, topic="clouds")

        assert candidates[0].needs_human_review is False


class TestDuplicateAssetRejection:
    def test_same_download_url_returned_twice_is_deduped(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(url="https://videos.pexels.com/same-clip.mp4")
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["query one", "query two"], count=5, topic="",
            )

        selected = [c for c in candidates if c.selected]
        assert len(selected) == 1
        rejected_as_dup = [c for c in candidates if c.rejection_reason == "duplicate asset — already considered for this video"]
        assert len(rejected_as_dup) == 1


class TestDestinationFilenamesAreGloballyUnique:
    """Regression test for a real, confirmed defect (2026-07-15
    validation render, GitHub Actions run 29459845835): the destination
    filename used to be built from a counter scoped to ONE call's own
    candidate list (enumerate()'s index / len(all_candidates)) — every
    SEPARATE call to search_footage_with_provenance() or fetch_footage()
    (one per scene, for any multi-scene video — not new to the hybrid
    pilot; every multi-scene Tech/Luxury/Finance video already called
    fetch_footage_fn once per scene) restarted that counter at 0, so a
    later scene's download silently overwrote an earlier scene's file on
    disk at the identical path — confirmed via an actual extracted frame
    showing a later scene's real footage where an earlier scene's own,
    correctly-recorded-provenance download was expected."""

    def _search_once(self, query_url_suffix):
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(url=f"https://videos.pexels.com/{query_url_suffix}.mp4")
        mock_resp.raise_for_status = lambda: None
        downloaded_dests = []

        def tracking_download(url, dest):
            downloaded_dests.append(str(dest))
            return str(dest)

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", side_effect=tracking_download):
            fetch_footage.search_footage_with_provenance(["query"], count=1, topic="")
        return downloaded_dests[0]

    def test_two_separate_calls_never_collide_on_the_same_destination_path(self, monkeypatch):
        """The exact confirmed scenario: two SEPARATE calls (standing in
        for two different scenes' background/footage searches), each
        with exactly one candidate — the old len(all_candidates)-based
        naming would give both call's first candidate the identical
        'clip_000_pexels.mp4' path."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        dest1 = self._search_once("clip-a")
        dest2 = self._search_once("clip-b")
        assert dest1 != dest2

    def test_fetch_footage_two_separate_calls_never_collide_either(self, monkeypatch):
        """Same defect, same fix, in the legacy fetch_footage() path
        (what daily_upload.yml's production pipeline actually calls)."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")

        def _call(url_suffix):
            mock_resp = MagicMock()
            mock_resp.json.return_value = make_pexels_response(url=f"https://videos.pexels.com/{url_suffix}.mp4")
            mock_resp.raise_for_status = lambda: None
            downloaded_dests = []

            def tracking_download(url, dest):
                downloaded_dests.append(str(dest))
                return str(dest)

            with patch("fetch_footage.requests.get", return_value=mock_resp), \
                 patch("fetch_footage._download_clip", side_effect=tracking_download):
                fetch_footage.fetch_footage(["query"], count=1, topic="")
            return downloaded_dests[0]

        dest1 = _call("clip-a")
        dest2 = _call("clip-b")
        assert dest1 != dest2


class TestDoesNotTouchProductionFetchFootage:
    def test_fetch_footage_function_unchanged(self, monkeypatch):
        """fetch_footage() itself (what youtube/pipeline.py calls in
        production) must still work exactly as before — this new module
        is purely additive."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            paths = fetch_footage.fetch_footage(["growth"], count=1, topic="growth")

        assert paths == ["/tmp/clip.mp4"]


class TestPreRenderQualificationOptIn:
    """NDCH Finance stop-paid-render-retry-loop mission (2026-07-26):
    enforce_pre_render_qualification is opt-in (default False), so every
    test above (and every non-Finance caller) is completely unaffected.
    These tests exercise the opt-in path directly."""

    def test_default_behavior_unaffected_when_flag_omitted(self, monkeypatch):
        """The exact same call as the very first test in this file,
        just confirming the new parameter's default doesn't change
        anything when omitted."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None

        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"):
            candidates = fetch_footage.search_footage_with_provenance(["growth"], count=1, topic="growth")

        assert len([c for c in candidates if c.selected]) == 1

    def test_denylisted_asset_skipped_before_download(self, monkeypatch):
        """A candidate whose stable asset ID is already in the rejected
        registry must never even be downloaded — the direct fix for the
        confirmed real defect (the same calendar clip re-downloaded and
        re-rendered on separate paid attempts)."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            url="https://videos.pexels.com/video-files/1/1.mp4",
            page_url="https://www.pexels.com/video/flipping-calendar-pages-in-motion-35332817/",
        )
        mock_resp.raise_for_status = lambda: None

        download_calls = []
        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", side_effect=lambda *a, **k: download_calls.append(a) or "/tmp/clip.mp4"), \
             patch(
                 "v2.asset_qualification.load_registry",
                 return_value={"pexels:35332817": {"rejection_scope": "permanent"}},
             ):
            candidates = fetch_footage.search_footage_with_provenance(
                ["calendar"], count=1, topic="calendar", enforce_pre_render_qualification=True,
            )

        assert download_calls == []  # never downloaded
        assert all(not c.selected for c in candidates)
        assert any("denylisted" in (c.rejection_reason or "") for c in candidates)

    def test_rejected_pixel_qualification_skips_candidate(self, monkeypatch):
        """A candidate that isn't yet denylisted but whose own pixels
        screen as REJECTED must not be selected."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            url="https://videos.pexels.com/video-files/2/2.mp4",
            page_url="https://www.pexels.com/video/some-new-clip-99999/",
        )
        mock_resp.raise_for_status = lambda: None

        fake_record = type("R", (), {"status": "REJECTED", "reason": "confidence 0.9"})()
        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"), \
             patch("v2.asset_qualification.load_registry", return_value={}), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record):
            candidates = fetch_footage.search_footage_with_provenance(
                ["x"], count=1, topic="x", enforce_pre_render_qualification=True,
            )

        assert all(not c.selected for c in candidates)
        assert any("pre-render qualification: REJECTED" in (c.rejection_reason or "") for c in candidates)

    def test_approved_pixel_qualification_selects_candidate(self, monkeypatch):
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            url="https://videos.pexels.com/video-files/3/3.mp4",
            page_url="https://www.pexels.com/video/some-clean-clip-88888/",
        )
        mock_resp.raise_for_status = lambda: None

        fake_record = type("R", (), {"status": "APPROVED", "reason": "confidence 0.0"})()
        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"), \
             patch("v2.asset_qualification.load_registry", return_value={}), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record):
            candidates = fetch_footage.search_footage_with_provenance(
                ["x"], count=1, topic="x", enforce_pre_render_qualification=True,
            )

        selected = [c for c in candidates if c.selected]
        assert len(selected) == 1
        assert selected[0].local_path == "/tmp/clip.mp4"

    def test_review_required_pixel_qualification_skips_candidate_too(self, monkeypatch):
        """Per the mission's explicit rule: REVIEW_REQUIRED is not
        treated as approved for unattended rendering, and not treated
        as a permanent rejection either — it is simply not selected
        this pass."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            url="https://videos.pexels.com/video-files/4/4.mp4",
            page_url="https://www.pexels.com/video/a-clock-face-77777/",
        )
        mock_resp.raise_for_status = lambda: None

        fake_record = type("R", (), {"status": "REVIEW_REQUIRED", "reason": "confidence 0.5"})()
        with patch("fetch_footage.requests.get", return_value=mock_resp), \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"), \
             patch("v2.asset_qualification.load_registry", return_value={}), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record):
            candidates = fetch_footage.search_footage_with_provenance(
                ["x"], count=1, topic="x", enforce_pre_render_qualification=True,
            )

        assert all(not c.selected for c in candidates)
        assert any(c.needs_human_review for c in candidates)


class TestApprovedPoolFirst:
    """Production-throughput fix (2026-08-07): when storage/channel/role
    are supplied alongside enforce_pre_render_qualification=True, a
    durably-approved pool asset for that role is selected FIRST, before
    any live provider search — the direct fix for "every render re-earns
    clean footage from a random draw, every time." """

    def _storage_with_one_approved(self, tmp_path, **overrides):
        from v2.schema import AssetRecord
        from v2.storage import LocalFileStorageAdapter

        storage = LocalFileStorageAdapter(str(tmp_path / "durable"))
        defaults = dict(
            source_provider="pexels", local_path_or_storage_key="https://videos.pexels.com/pool_clip.mp4",
            file_hash="pool_hash_abc", channel="finance", visual_archetype="",
            asset_id="pexels:12345", source_url="https://videos.pexels.com/pool_clip.mp4",
            provider_asset_id="12345", roles=["HOOK_HYBRID"], approval_status="machine_approved",
        )
        defaults.update(overrides)
        storage.put_asset(AssetRecord(**defaults))
        return storage

    def test_pool_hit_selected_without_any_live_provider_call(self, tmp_path, monkeypatch):
        storage = self._storage_with_one_approved(tmp_path)
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")

        with patch("fetch_footage.requests.get") as mock_get, \
             patch("fetch_footage._download_clip", return_value="/tmp/pool_clip.mp4"), \
             patch("fetch_footage._sha256_of_file", return_value="pool_hash_abc"):
            candidates = fetch_footage.search_footage_with_provenance(
                ["cloud time lapse"], count=1, topic="mortgage", enforce_pre_render_qualification=True,
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )

        mock_get.assert_not_called()  # no live Pexels/Pixabay search at all
        selected = [c for c in candidates if c.selected]
        assert len(selected) == 1
        assert selected[0].local_path == "/tmp/pool_clip.mp4"
        assert selected[0].license == "approved_pool"

    def test_pool_hit_bumps_use_count_and_sets_cooldown(self, tmp_path, monkeypatch):
        storage = self._storage_with_one_approved(tmp_path)
        with patch("fetch_footage._download_clip", return_value="/tmp/pool_clip.mp4"), \
             patch("fetch_footage._sha256_of_file", return_value="pool_hash_abc"):
            fetch_footage.search_footage_with_provenance(
                [], count=1, topic="mortgage", enforce_pre_render_qualification=True,
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )

        asset = storage.get_asset("pexels:12345")
        assert asset.use_count == 2  # AssetRecord defaults use_count=1, then +1 on reuse
        assert asset.cooldown_until is not None

    def test_checksum_mismatch_falls_through_to_requalification_not_blind_trust(self, tmp_path):
        """Law: trust a prior approval only when the provider asset's
        actual content hasn't changed — a hash mismatch after
        re-downloading must not be silently accepted as-is."""
        storage = self._storage_with_one_approved(tmp_path, file_hash="original_hash")
        fake_record = type("R", (), {"status": "APPROVED", "reason": "requalified"})()

        with patch("fetch_footage._download_clip", return_value="/tmp/pool_clip.mp4"), \
             patch("fetch_footage._sha256_of_file", return_value="a_totally_different_hash"), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record) as mock_qualify:
            candidates = fetch_footage.search_footage_with_provenance(
                [], count=1, topic="mortgage", enforce_pre_render_qualification=True,
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )

        mock_qualify.assert_called_once()  # requalified, not blindly trusted
        assert any(c.selected for c in candidates)

    def test_pool_miss_falls_through_to_live_search(self, tmp_path, monkeypatch):
        """No approved asset for this role -> falls through to the
        existing live-search-and-screen path unchanged."""
        from v2.storage import LocalFileStorageAdapter

        storage = LocalFileStorageAdapter(str(tmp_path / "durable"))  # empty pool
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response(
            url="https://videos.pexels.com/video-files/5/5.mp4",
            page_url="https://www.pexels.com/video/fresh-clip-55555/",
        )
        mock_resp.raise_for_status = lambda: None
        fake_record = type("R", (), {"status": "APPROVED", "reason": "confidence 0.0"})()

        with patch("fetch_footage.requests.get", return_value=mock_resp) as mock_get, \
             patch("fetch_footage._download_clip", return_value="/tmp/fresh_clip.mp4"), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record) as mock_qualify:
            candidates = fetch_footage.search_footage_with_provenance(
                ["mortgage"], count=1, topic="mortgage", enforce_pre_render_qualification=True,
                storage=storage, channel="finance", role="HOOK_HYBRID",
            )

        mock_get.assert_called()  # live search DID happen
        # The newly-approved result is persisted through the same storage/channel/role.
        assert mock_qualify.call_args.kwargs["storage"] is storage
        assert mock_qualify.call_args.kwargs["channel"] == "finance"
        assert mock_qualify.call_args.kwargs["role"] == "HOOK_HYBRID"
        assert any(c.selected for c in candidates)

    def test_omitting_storage_channel_role_never_touches_the_pool(self, monkeypatch):
        """Purely additive — every existing caller/test that doesn't
        pass storage/channel/role must behave exactly as before."""
        monkeypatch.setenv("PEXELS_API_KEY", "fake-key")
        mock_resp = MagicMock()
        mock_resp.json.return_value = make_pexels_response()
        mock_resp.raise_for_status = lambda: None
        fake_record = type("R", (), {"status": "APPROVED", "reason": "confidence 0.0"})()

        with patch("fetch_footage.requests.get", return_value=mock_resp) as mock_get, \
             patch("fetch_footage._download_clip", return_value="/tmp/clip.mp4"), \
             patch("v2.asset_qualification.qualify_candidate", return_value=fake_record):
            candidates = fetch_footage.search_footage_with_provenance(
                ["growth"], count=1, topic="growth", enforce_pre_render_qualification=True,
            )

        mock_get.assert_called()
        assert len([c for c in candidates if c.selected]) == 1
