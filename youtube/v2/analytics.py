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
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from v2.schema import DataState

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
