"""
youtube/v2/cost.py
Cost aggregation across generation calls. Cost-efficiency metrics inherit
the same truth model as the performance data they're divided by — never
computed from broken/unavailable denominators.

See docs/v2/COST_MODEL.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from v2.providers import GenerationLog
from v2.schema import DataState


@dataclass
class VideoCostSummary:
    video_id: str
    total_cost_usd: float
    cost_by_provider: dict[str, float] = field(default_factory=dict)
    had_any_failure: bool = False
    logs: list[GenerationLog] = field(default_factory=list)


def aggregate_video_cost(video_id: str, logs: list[GenerationLog]) -> VideoCostSummary:
    """
    Sums cost across all generation calls for one video. A call with
    cost_usd=None (e.g. an unknown model, per estimate_openai_cost's
    documented behavior) contributes 0 to the total but does NOT silently
    vanish — it's still present in `logs` and flips had_any_failure if it
    also failed, so a cost summary of "$0.02" never hides a real failed
    call behind an artificially low number.
    """
    total = 0.0
    by_provider: dict[str, float] = {}
    had_failure = False

    for log in logs:
        cost = log.cost_usd or 0.0
        total += cost
        by_provider[log.provider] = by_provider.get(log.provider, 0.0) + cost
        if not log.succeeded:
            had_failure = True

    return VideoCostSummary(
        video_id=video_id, total_cost_usd=round(total, 6),
        cost_by_provider={k: round(v, 6) for k, v in by_provider.items()},
        had_any_failure=had_failure, logs=logs,
    )


def cost_per_accepted_video(costs: list[VideoCostSummary], accepted_count: int) -> Optional[float]:
    """None (not zero, not a divide-by-zero crash) when nothing was accepted yet."""
    if accepted_count <= 0:
        return None
    total = sum(c.total_cost_usd for c in costs)
    return round(total / accepted_count, 6)


def cost_per_1000_views(
    total_cost_usd: float,
    views: Optional[float],
    views_state: DataState,
) -> tuple[Optional[float], DataState]:
    """
    Refuses to compute from broken view data — mirrors
    youtube/v2/analytics.py's estimate_revenue() pattern exactly, since
    this is the same class of bug (a cost-efficiency number silently
    computed from a placeholder or a failed fetch would be just as
    misleading as the confirmed hardcoded-200-views revenue bug).
    """
    if views_state not in (DataState.LIVE, DataState.MEASURED_ZERO) or views is None:
        return None, DataState.UNAVAILABLE
    if views == 0:
        return None, DataState.UNAVAILABLE  # cost/0 views is undefined, not infinite-and-displayable
    return round((total_cost_usd / views) * 1000, 6), DataState.ESTIMATED


def cost_per_subscriber(
    total_cost_usd: float,
    subscribers_gained: Optional[int],
    subscribers_state: DataState,
) -> tuple[Optional[float], DataState]:
    if subscribers_state not in (DataState.LIVE, DataState.MEASURED_ZERO) or subscribers_gained is None:
        return None, DataState.UNAVAILABLE
    if subscribers_gained == 0:
        return None, DataState.UNAVAILABLE
    return round(total_cost_usd / subscribers_gained, 6), DataState.ESTIMATED
