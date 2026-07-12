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
