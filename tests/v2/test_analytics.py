"""
tests/v2/test_analytics.py
Verifies the direct fix for ab_test.py's always-zero view-fetch bug.

Run: python -m pytest tests/v2/test_analytics.py -v
"""

from datetime import datetime, timedelta, timezone

from v2.analytics import demote_if_stale, estimate_revenue, fetch_video_views, is_fresh
from v2.schema import DataState


class FakeHttpError(Exception):
    def __init__(self, status_code):
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}")


class FakeVideosListRequest:
    def __init__(self, response=None, exception=None):
        self._response = response
        self._exception = exception

    def execute(self):
        if self._exception:
            raise self._exception
        return self._response


class FakeVideosResource:
    def __init__(self, response=None, exception=None):
        self._response = response
        self._exception = exception

    def list(self, part, id):  # noqa: A002
        return FakeVideosListRequest(self._response, self._exception)


class FakeYouTubeClient:
    def __init__(self, response=None, exception=None):
        self._videos = FakeVideosResource(response, exception)

    def videos(self):
        return self._videos


class TestFetchVideoViews:
    def test_real_views_returns_live(self):
        client = FakeYouTubeClient(response={"items": [{"statistics": {"viewCount": "42"}}]})
        views, state = fetch_video_views(client, "vid123")
        assert views == 42.0
        assert state == DataState.LIVE

    def test_genuine_zero_is_measured_zero_not_error(self):
        client = FakeYouTubeClient(response={"items": [{"statistics": {"viewCount": "0"}}]})
        views, state = fetch_video_views(client, "vid123")
        assert views == 0.0
        assert state == DataState.MEASURED_ZERO

    def test_network_failure_is_api_error_not_zero(self):
        """
        This is the exact scenario that was silently producing `0` in
        production for 266/266 sampled A/B evaluations.
        """
        client = FakeYouTubeClient(exception=ConnectionError("timed out"))
        views, state = fetch_video_views(client, "vid123")
        assert views is None
        assert state == DataState.API_ERROR
        assert state != DataState.MEASURED_ZERO

    def test_auth_failure_is_unauthorized_not_zero(self):
        client = FakeYouTubeClient(exception=FakeHttpError(401))
        views, state = fetch_video_views(client, "vid123")
        assert views is None
        assert state == DataState.UNAUTHORIZED

    def test_forbidden_is_unauthorized(self):
        client = FakeYouTubeClient(exception=FakeHttpError(403))
        views, state = fetch_video_views(client, "vid123")
        assert state == DataState.UNAUTHORIZED

    def test_server_error_is_api_error(self):
        client = FakeYouTubeClient(exception=FakeHttpError(500))
        views, state = fetch_video_views(client, "vid123")
        assert state == DataState.API_ERROR

    def test_empty_items_is_unavailable_not_zero(self):
        """Deleted or private video — a different failure mode than API error."""
        client = FakeYouTubeClient(response={"items": []})
        views, state = fetch_video_views(client, "vid123")
        assert views is None
        assert state == DataState.UNAVAILABLE

    def test_all_four_states_are_mutually_distinguishable(self):
        """
        The core guarantee: LIVE, MEASURED_ZERO, API_ERROR, and UNAVAILABLE
        must never collapse into the same observable outcome the way the
        old _get_video_views() collapsed everything into a bare `0`.
        """
        outcomes = {
            fetch_video_views(FakeYouTubeClient(response={"items": [{"statistics": {"viewCount": "5"}}]}), "a"),
            fetch_video_views(FakeYouTubeClient(response={"items": [{"statistics": {"viewCount": "0"}}]}), "b"),
            fetch_video_views(FakeYouTubeClient(exception=ConnectionError()), "c"),
            fetch_video_views(FakeYouTubeClient(response={"items": []}), "d"),
        }
        assert len(outcomes) == 4


class TestFreshness:
    def test_recent_capture_is_fresh(self):
        assert is_fresh(datetime.now(timezone.utc) - timedelta(hours=1)) is True

    def test_old_capture_is_not_fresh(self):
        assert is_fresh(datetime.now(timezone.utc) - timedelta(hours=48)) is False

    def test_demote_if_stale_only_touches_live_and_zero(self):
        old = datetime.now(timezone.utc) - timedelta(days=3)
        v, s = demote_if_stale(12.0, DataState.LIVE, old)
        assert s == DataState.STALE
        assert v == 12.0  # value preserved, just the trust label changes

        v2, s2 = demote_if_stale(None, DataState.API_ERROR, old)
        assert s2 == DataState.API_ERROR  # error states are not "demoted" to stale


class TestEstimateRevenue:
    def test_computes_from_real_views(self):
        revenue, state, formula = estimate_revenue(views=1000, views_state=DataState.LIVE, rpm=30)
        assert revenue == 30.0
        assert state == DataState.ESTIMATED
        assert "rpm=30" in formula

    def test_zero_views_is_zero_revenue_not_unavailable(self):
        revenue, state, _ = estimate_revenue(views=0, views_state=DataState.MEASURED_ZERO, rpm=30)
        assert revenue == 0.0
        assert state == DataState.ESTIMATED

    def test_refuses_to_estimate_from_broken_view_data(self):
        """
        Direct fix for dashboard/earnings_tracker.py's hardcoded 200 and
        web/lib/pipeline/index.ts's `run.views ?? 200` — when views aren't
        real, revenue must not be computed from a placeholder.
        """
        revenue, state, _ = estimate_revenue(views=None, views_state=DataState.API_ERROR, rpm=30)
        assert revenue is None
        assert state == DataState.UNAVAILABLE
