"""
youtube/v2/analytics.py
Truthful performance fetching — the direct fix for youtube/ab_test.py's
_get_video_views(), which returns 0 on ANY failure (network error, auth
failure, empty API response) with no way to tell that apart from a real
zero. Confirmed root cause of the always-zero A/B telemetry documented in
docs/audits/REPOSITORY_CAUSAL_TRACEBACK.md Item 2b.

Every function here returns (value, DataState) — never a bare number.
Guardrail #9: "Never treat an API failure as zero views." This module is
where that guardrail becomes code instead of a sentence.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any, Optional

from v2.schema import DataState, MetricValue

if TYPE_CHECKING:
    from v2.storage import StorageAdapter

logger = logging.getLogger("v2.analytics")

# A snapshot older than this is STALE rather than LIVE, regardless of how it
# was originally fetched.
FRESHNESS_WINDOW = timedelta(hours=6)


class CredentialError(Exception):
    """Raised by the caller-supplied client factory on auth failure."""


def fetch_video_views(
    youtube_client: Any,
    video_id: str,
) -> tuple[Optional[float], DataState]:
    """
    Fetch the current view count for a video from the YouTube Data API.

    Returns (views, state):
      (12.0, LIVE)           — successful fetch, 12 real views
      (0.0, MEASURED_ZERO)   — successful fetch, genuinely zero views
      (None, API_ERROR)      — request failed (network, 5xx, malformed response)
      (None, UNAUTHORIZED)   — request failed on auth (expired/invalid/revoked credential)
      (None, UNAVAILABLE)    — request succeeded but returned no matching video (deleted/private)

    This is a drop-in behavioral replacement for ab_test.py's
    _get_video_views(), which collapses all four of the above into a single
    silent `0`.
    """
    try:
        resp = youtube_client.videos().list(part="statistics", id=video_id).execute()
    except Exception as exc:  # noqa: BLE001
        state = _classify_exception(exc)
        logger.warning("[v2.analytics] fetch_video_views(%s) failed: %s (%s)", video_id, exc, state.value)
        return None, state

    items = resp.get("items", [])
    if not items:
        logger.info("[v2.analytics] fetch_video_views(%s): no matching video in response", video_id)
        return None, DataState.UNAVAILABLE

    raw_count = items[0].get("statistics", {}).get("viewCount")
    if raw_count is None:
        return None, DataState.UNAVAILABLE

    views = float(raw_count)
    if views == 0:
        return 0.0, DataState.MEASURED_ZERO
    return views, DataState.LIVE


def _classify_exception(exc: Exception) -> DataState:
    """
    Best-effort classification of a googleapiclient HttpError (or any
    exception) into UNAUTHORIZED vs API_ERROR. Falls back to API_ERROR when
    the exception shape doesn't expose a status code (e.g. network timeout).
    """
    status_code = getattr(exc, "status_code", None) or getattr(exc, "resp", None) and getattr(
        exc.resp, "status", None
    )
    try:
        status_code = int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        status_code = None

    if status_code in (401, 403):
        return DataState.UNAUTHORIZED
    return DataState.API_ERROR


def is_fresh(captured_at: datetime, now: Optional[datetime] = None) -> bool:
    """Whether a previously-captured value is still within its freshness window."""
    now = now or datetime.now(timezone.utc)
    if captured_at.tzinfo is None:
        captured_at = captured_at.replace(tzinfo=timezone.utc)
    return (now - captured_at) <= FRESHNESS_WINDOW


def demote_if_stale(value: Optional[float], state: DataState, captured_at: datetime) -> tuple[Optional[float], DataState]:
    """
    A value fetched successfully an hour ago is LIVE. The same value read
    from cache 3 days later is STALE — same number, different trust level.
    Only LIVE and MEASURED_ZERO ever get demoted; error/unavailable states
    are left as-is (they're already "not live").
    """
    if state in (DataState.LIVE, DataState.MEASURED_ZERO) and not is_fresh(captured_at):
        return value, DataState.STALE
    return value, state


def estimate_revenue(
    views: Optional[float],
    views_state: DataState,
    rpm: float,
) -> tuple[Optional[float], DataState, str]:
    """
    Direct replacement for dashboard/earnings_tracker.py's hardcoded
    `avg_views_per_video = 200` and web/lib/pipeline/index.ts's `views ?? 200`.

    Returns (revenue, state, formula_description). Revenue is only ever
    ESTIMATED (never claims to be LIVE, since AdSense-reported actual
    revenue isn't wired up anywhere in this codebase) — but critically, it
    is None with state=UNAVAILABLE when views themselves aren't real,
    rather than silently computing a number from a placeholder view count.
    """
    formula = f"views * rpm / 1000 (rpm={rpm})"
    if views_state not in (DataState.LIVE, DataState.MEASURED_ZERO) or views is None:
        return None, DataState.UNAVAILABLE, formula
    revenue = (views * rpm) / 1000
    return revenue, DataState.ESTIMATED, formula


# ---------------------------------------------------------------------------
# Analytics completeness (docs/v2/ANALYTICS_COMPLETENESS.md)
#
# Answers a different question than any single fetch: "of the videos old
# enough that we SHOULD have captured a performance snapshot at this
# horizon by now, how many actually got one?" A pipeline that silently
# stops capturing snapshots for a channel (a broken cron, a revoked
# credential nobody noticed) doesn't look like an error anywhere else in
# this system — every individual fetch_video_views() call that never
# happened just... doesn't happen. This is the one signal that would
# actually surface that gap, which is why it's a Stage A blocker
# (STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD below), not just a dashboard tile.
# ---------------------------------------------------------------------------

COMPLETENESS_HORIZON_HOURS: dict[str, float] = {
    "1h": 1, "6h": 6, "24h": 24, "72h": 72, "7d": 168, "30d": 720,
}

DEFAULT_TOLERANCE_WINDOW = timedelta(hours=2)

# Below this completeness percentage for any horizon, Stage A must not
# proceed to promote/expand — see docs/v2/PRODUCTION_READINESS_CHECKLIST.md.
STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD = 80.0

# How far back to look for videos that are "expected" to have reached a
# given horizon. Without this, a channel with a multi-year history would
# have ancient, never-going-to-be-captured videos permanently dragging
# completeness toward 0% for large horizons.
DEFAULT_EXPECTED_LOOKBACK = timedelta(days=90)


@dataclass
class AnalyticsCompletenessReport:
    """The dashboard-facing shape (mirrors
    web/lib/pipeline/v2/schema.ts's AnalyticsCompletenessSchema) — the raw
    counts behind the single MetricValue compute_analytics_completeness()
    returns, since a human investigating a gap needs "furthermore, how many
    videos" gap, not just a percentage."""
    channel: str
    horizon: str
    expected_count: int
    captured_count: int
    completeness: MetricValue


def _publication_time(video: Any) -> Optional[datetime]:
    pt = getattr(video, "publication_time", None)
    if pt is None:
        return None
    if pt.tzinfo is None:
        pt = pt.replace(tzinfo=timezone.utc)
    return pt


def analytics_completeness_report(
    storage: "StorageAdapter",
    channel: str,
    horizon: str,
    tolerance_window: timedelta = DEFAULT_TOLERANCE_WINDOW,
    expected_lookback: timedelta = DEFAULT_EXPECTED_LOOKBACK,
    now: Optional[datetime] = None,
) -> AnalyticsCompletenessReport:
    """
    Full report: expected_count (uploaded videos in `channel` old enough
    that `horizon` should already have been captured, published within
    `expected_lookback`), captured_count (how many of those actually have a
    PerformanceSnapshot with hours_since_publish within `tolerance_window`
    of the target horizon AND a real — LIVE or MEASURED_ZERO — status; an
    API_ERROR/UNAUTHORIZED snapshot means an attempt happened but produced
    no usable data, which is exactly the gap this exists to surface, so it
    does NOT count as captured).
    """
    if horizon not in COMPLETENESS_HORIZON_HOURS:
        raise ValueError(f"Unknown horizon {horizon!r} — expected one of {sorted(COMPLETENESS_HORIZON_HOURS)}")

    now = now or datetime.now(timezone.utc)
    target_hours = COMPLETENESS_HORIZON_HOURS[horizon]
    tolerance_hours = tolerance_window.total_seconds() / 3600.0

    videos = storage.query_videos(channel, upload_status="uploaded")

    expected = []
    for video in videos:
        published_at = _publication_time(video)
        if published_at is None:
            continue
        age = now - published_at
        if age < timedelta(hours=target_hours):
            continue  # too recent — this horizon hasn't arrived yet, not a gap
        if age > expected_lookback:
            continue  # too old to hold against current capture health
        expected.append(video)

    captured_count = 0
    for video in expected:
        history = storage.get_performance_history(video.video_id)
        for snapshot in history:
            if snapshot.status not in (DataState.LIVE, DataState.MEASURED_ZERO):
                continue
            if abs(snapshot.hours_since_publish - target_hours) <= tolerance_hours:
                captured_count += 1
                break

    expected_count = len(expected)
    if expected_count == 0:
        completeness = MetricValue(value=None, state=DataState.UNAVAILABLE, source="analytics_completeness")
    else:
        pct = (captured_count / expected_count) * 100.0
        completeness = MetricValue.live(pct, source="analytics_completeness")

    return AnalyticsCompletenessReport(
        channel=channel, horizon=horizon,
        expected_count=expected_count, captured_count=captured_count,
        completeness=completeness,
    )


def compute_analytics_completeness(
    storage: "StorageAdapter",
    channel: str,
    horizon: str,
    tolerance_window: timedelta = DEFAULT_TOLERANCE_WINDOW,
) -> MetricValue:
    """
    The mission-specified entry point: what fraction of videos old enough
    to have reached `horizon` actually have a real captured snapshot there,
    as a single MetricValue (None/UNAVAILABLE when there's nothing old
    enough yet to assess — never a misleading 0% or 100%). See
    analytics_completeness_report() for the full expected/captured
    breakdown used by the dashboard and by check_for_completeness_gaps().
    """
    return analytics_completeness_report(storage, channel, horizon, tolerance_window).completeness


def check_for_completeness_gaps(
    storage: "StorageAdapter",
    channels: list[str],
    horizons: Optional[list[str]] = None,
    threshold: float = STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD,
) -> list[dict[str, Any]]:
    """
    Returns one alert dict (shape matches web/lib/pipeline/v2/schema.ts's
    AlertSchema, type="missing_channel_data") per (channel, horizon) whose
    completeness is measurable but below `threshold`. A horizon with no
    expected videos yet (MetricValue.state == UNAVAILABLE) is not a gap —
    there's nothing to have captured yet, so nothing to alert on.
    """
    horizons = horizons or list(COMPLETENESS_HORIZON_HOURS)
    alerts: list[dict[str, Any]] = []
    for channel in channels:
        for horizon in horizons:
            report = analytics_completeness_report(storage, channel, horizon)
            if report.completeness.state != DataState.LIVE:
                continue
            if report.completeness.value is not None and report.completeness.value < threshold:
                alerts.append({
                    "type": "missing_channel_data",
                    "channel": channel,
                    "message": (
                        f"{channel}/{horizon} analytics completeness is "
                        f"{report.completeness.value:.1f}% ({report.captured_count}/{report.expected_count} "
                        f"expected snapshots captured) — below the {threshold:.0f}% Stage A blocker threshold."
                    ),
                    "severity": "critical" if report.completeness.value < threshold / 2 else "warning",
                })
    return alerts


def stage_a_blocked_by_analytics_gaps(
    storage: "StorageAdapter",
    channels: list[str],
    horizons: Optional[list[str]] = None,
    threshold: float = STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD,
) -> bool:
    """True when any measurable channel/horizon completeness is below
    threshold — the actual Stage A blocker check, callable from a rollout
    gate or CI step rather than left as a policy statement in a doc."""
    return len(check_for_completeness_gaps(storage, channels, horizons, threshold)) > 0
