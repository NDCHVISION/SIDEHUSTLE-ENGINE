# Analytics Completeness

Phase 7 of the integration/parity pass. Referenced but not yet built as of the prior pass's rewrite of [`ANALYTICS_AND_EXPERIMENTATION.md`](ANALYTICS_AND_EXPERIMENTATION.md); implemented in this pass in `youtube/v2/analytics.py`.

## The question this answers
Every other analytics function in this codebase answers "what did we measure for this one video." None of them answer "of the videos old enough that we should have a snapshot by now, how many actually got one?" A pipeline that silently stops capturing snapshots for a channel — a broken cron, a revoked credential nobody noticed, a schema change nothing caught — doesn't look like an error anywhere else in the system; every individual capture that never happened just... doesn't happen, and nothing is watching for the absence. This is that watch.

## `compute_analytics_completeness(storage, channel, horizon, tolerance_window) -> MetricValue`
The mission-specified entry point. Returns a single `MetricValue`:
- `state=UNAVAILABLE, value=None` when there are no videos yet old enough for `horizon` to apply (nothing to assess — not a 0%, not a gap).
- `state=LIVE, value=<percentage>` otherwise: `captured_count / expected_count * 100`.

`horizon` ∈ `{"1h", "6h", "24h", "72h", "7d", "30d"}` (`COMPLETENESS_HORIZON_HOURS`, matches `CAPTURE_HORIZONS` in [`ANALYTICS_AND_EXPERIMENTATION.md`](ANALYTICS_AND_EXPERIMENTATION.md) and `web/lib/pipeline/v2/schema.ts`).

### Definitions
- **Expected**: an `upload_status="uploaded"` video in `channel`, published at least `horizon` hours ago, and published within the last `DEFAULT_EXPECTED_LOOKBACK` (90 days) — the lookback keeps old catalog history from permanently dragging a large horizon's completeness down for videos nobody's watching capture health on anymore.
- **Captured**: that video has a `PerformanceSnapshot` with `hours_since_publish` within `tolerance_window` (default 2h) of the target, **and** `status` is `LIVE` or `MEASURED_ZERO`. An `API_ERROR`/`UNAUTHORIZED` snapshot means an attempt happened but produced no usable data — that's exactly the gap this exists to surface, so it does not count as captured.

## `analytics_completeness_report(...) -> AnalyticsCompletenessReport`
The full breakdown (`channel`, `horizon`, `expected_count`, `captured_count`, `completeness: MetricValue`) — mirrors `web/lib/pipeline/v2/schema.ts`'s `AnalyticsCompletenessSchema` field-for-field, minus the flattened `completenessPct` (the dashboard reads `.completeness.value`). This is what a human investigating a gap needs — "25%" alone doesn't say whether that's 1-of-4 or 250-of-1000.

## Alerting: `check_for_completeness_gaps(storage, channels, horizons, threshold) -> list[dict]`
Runs `analytics_completeness_report()` across every `(channel, horizon)` pair and returns one alert (shape matches `AlertSchema`, `type="missing_channel_data"`) for each measurable gap below `threshold` (default `STAGE_A_COMPLETENESS_BLOCKER_THRESHOLD = 80.0`). Severity is `"critical"` below half the threshold, `"warning"` otherwise. A horizon with no expected videos yet is not a gap and does not alert.

## Stage A blocker: `stage_a_blocked_by_analytics_gaps(storage, channels, horizons, threshold) -> bool`
`True` whenever `check_for_completeness_gaps()` returns anything. This is a real, callable gate — intended to be checked from a rollout/CI step before Stage A proceeds to any promotion or cadence increase, not left as a policy sentence with nothing enforcing it (the same category of gap [`ANALYTICS_AND_EXPERIMENTATION.md`](ANALYTICS_AND_EXPERIMENTATION.md)'s promotion co-requirements section was found to have, and fixed the same way — see `verify_promotion_co_requirements()`).

## Dashboard exposure
`analytics_completeness_report()`'s output maps directly onto `web/lib/pipeline/v2/schema.ts`'s `AnalyticsCompletenessSchema` (`channel`, `horizon`, `expectedCount`, `capturedCount`, `completenessPct`) — see [`DASHBOARD_SPEC.md`](DASHBOARD_SPEC.md) for the panel this feeds. Wiring an actual dashboard API route to call `analytics_completeness_report()` per channel/horizon on a schedule is a small, mechanical follow-up once the dashboard's backend has a live `StorageAdapter` to call against (today `dry_run.py` runs entirely against a throwaway `LocalFileStorageAdapter`, not the dashboard's Redis instance).
