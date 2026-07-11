"""
tests/v2/test_cost.py
Cost aggregation tests.

Run: python -m pytest tests/v2/test_cost.py -v
"""

from v2.cost import (
    aggregate_video_cost,
    cost_per_1000_views,
    cost_per_accepted_video,
    cost_per_subscriber,
)
from v2.providers import GenerationLog
from v2.schema import DataState


def make_log(provider="openai", cost=0.05, succeeded=True):
    return GenerationLog(
        provider=provider, model="gpt-4o", prompt_version="v1", temperature=0.7,
        retry_count=0, latency_seconds=1.2, cost_usd=cost, succeeded=succeeded,
    )


class TestAggregateVideoCost:
    def test_sums_across_providers(self):
        logs = [make_log("openai", 0.05), make_log("elevenlabs", 0.10)]
        summary = aggregate_video_cost("vid_1", logs)
        assert summary.total_cost_usd == 0.15
        assert summary.cost_by_provider["openai"] == 0.05
        assert summary.cost_by_provider["elevenlabs"] == 0.10

    def test_none_cost_contributes_zero_not_crash(self):
        logs = [make_log("openai", None), make_log("gtts", 0.0)]
        summary = aggregate_video_cost("vid_1", logs)
        assert summary.total_cost_usd == 0.0

    def test_failed_call_flags_had_any_failure(self):
        logs = [make_log("openai", 0.05, succeeded=True), make_log("elevenlabs", None, succeeded=False)]
        summary = aggregate_video_cost("vid_1", logs)
        assert summary.had_any_failure is True

    def test_failed_call_does_not_hide_from_logs(self):
        """A failed call must still be visible in the summary, not silently dropped."""
        logs = [make_log("openai", None, succeeded=False)]
        summary = aggregate_video_cost("vid_1", logs)
        assert len(summary.logs) == 1
        assert summary.had_any_failure is True

    def test_empty_logs_produces_zero_cost_no_crash(self):
        summary = aggregate_video_cost("vid_1", [])
        assert summary.total_cost_usd == 0.0
        assert summary.had_any_failure is False


class TestCostPerAcceptedVideo:
    def test_divides_correctly(self):
        costs = [
            aggregate_video_cost("v1", [make_log(cost=0.10)]),
            aggregate_video_cost("v2", [make_log(cost=0.20)]),
        ]
        result = cost_per_accepted_video(costs, accepted_count=2)
        assert result == 0.15

    def test_zero_accepted_returns_none_not_divide_by_zero(self):
        costs = [aggregate_video_cost("v1", [make_log(cost=0.10)])]
        result = cost_per_accepted_video(costs, accepted_count=0)
        assert result is None


class TestCostPer1000Views:
    def test_computes_when_views_are_live(self):
        value, state = cost_per_1000_views(1.0, views=1000, views_state=DataState.LIVE)
        assert value == 1.0
        assert state == DataState.ESTIMATED

    def test_refuses_when_views_unavailable(self):
        """
        Direct mirror of the analytics.py estimate_revenue() fix — a
        cost-efficiency metric must not be computed from broken view data,
        the same bug class as the confirmed hardcoded-200-views issue.
        """
        value, state = cost_per_1000_views(1.0, views=None, views_state=DataState.API_ERROR)
        assert value is None
        assert state == DataState.UNAVAILABLE

    def test_refuses_when_views_are_zero(self):
        value, state = cost_per_1000_views(1.0, views=0, views_state=DataState.MEASURED_ZERO)
        assert value is None
        assert state == DataState.UNAVAILABLE

    def test_refuses_on_stale_data(self):
        value, state = cost_per_1000_views(1.0, views=500, views_state=DataState.STALE)
        assert value is None


class TestCostPerSubscriber:
    def test_computes_when_live(self):
        value, state = cost_per_subscriber(10.0, subscribers_gained=5, subscribers_state=DataState.LIVE)
        assert value == 2.0
        assert state == DataState.ESTIMATED

    def test_refuses_when_zero_subscribers(self):
        value, state = cost_per_subscriber(10.0, subscribers_gained=0, subscribers_state=DataState.MEASURED_ZERO)
        assert value is None

    def test_refuses_when_unavailable(self):
        value, state = cost_per_subscriber(10.0, subscribers_gained=None, subscribers_state=DataState.UNAVAILABLE)
        assert value is None
        assert state == DataState.UNAVAILABLE
