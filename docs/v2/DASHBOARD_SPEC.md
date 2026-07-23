# Dashboard Spec

Upgrades `web/` from a status page into an operating console. Extends the existing, working pattern (`ChannelCard`/`MetricsBar`/`EarningsPanel` components + `lib/pipeline/{index,kv,schema}.ts`) rather than replacing it — that architecture is sound, per [VERCEL_DASHBOARD_AUDIT.md](../audits/VERCEL_DASHBOARD_AUDIT.md); its problem was what data it was fed, not its structure.

## Sections
1. **Pipeline Health** — existing `MetricsBar`, extended with current feature-flag state (which `V2_*` flags are on) and last-successful-run per channel, sourced honestly (see labeling below).
2. **Channel Performance** — existing `ChannelCard`, extended with the channel-relative normalized score from [ANALYTICS_AND_EXPERIMENTATION.md](ANALYTICS_AND_EXPERIMENTATION.md), never a cross-channel raw comparison.
3. **Experiments** — list of `ExperimentRecord`s per channel, current `result`, confidence, sample size vs. minimum required.
4. **Content Queue** — every `VideoRecord` not yet `uploaded`, with `upload_status`, replacing the current system's "silently vanishes into an ephemeral GitHub Actions log" failure mode ([CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §5).
5. **Human Approval** — the review workflow from [QUALITY_GATE_SPEC.md](QUALITY_GATE_SPEC.md).
6. **Visual Health** — see below.
7. **Analytics Completeness** — % of published videos with a `PerformanceSnapshot` at each capture horizon (1h/6h/24h/72h/7d/30d), so a silent capture failure (like the confirmed always-zero A/B fetch) is visible as a completeness dip, not invisible.
8. **Monetization** — affiliate presence rate, CTA-type distribution, `estimate_revenue()` output ([`youtube/v2/analytics.py`](../../youtube/v2/analytics.py)) always labeled `ESTIMATED` with its formula shown, never presented as live revenue (no AdSense integration exists in this codebase).
9. **Cost** — per [COST_MODEL.md](COST_MODEL.md).
10. **Alerts** — analytics fetch failure, no successful pipeline run, credential failure, upload failure, static-video detection, abnormal duplicate rate, asset-generation fallback, missing channel data.

## Truthful labeling (the whole point)

Every displayed metric carries a visible `DataState` badge — `LIVE` / `MEASURED_ZERO` / `UNAVAILABLE` / `API_ERROR` / `UNAUTHORIZED` / `STALE` / `ESTIMATED` / `PLACEHOLDER` — implemented in `web/lib/pipeline/v2/schema.ts` as a Zod enum mirroring `youtube/v2/schema.py`'s `DataState` exactly (kept in sync manually; a schema-drift test in `tests/v2/test_schema.py`-equivalent TS test asserts the enum values match). No number is ever displayed without its state label sitting next to it — this is the direct fix for the current dashboard's `run.views ?? 200` and `avg_views_per_video = 200` (both confirmed, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §4), where a placeholder silently wears the same visual presentation as real data.

## Visual Health section detail

AI-generation success rate, stock-fallback rate, screen-recording usage rate, exact-duplicate rate, near-duplicate rate, archetype-fatigue score, first-frame-similarity score, mean semantic-relevance score, mean visual-novelty score, assets currently in cooldown, quality-gate rejection count and reasons. **All of this requires the Phase 2 data model to actually be populated** — confirmed impossible under the current schema (`PipelineRunSchema` has no asset/visual fields at all, [VERCEL_DASHBOARD_AUDIT.md](../audits/VERCEL_DASHBOARD_AUDIT.md)). This section reads from `AssetRecord`/`SceneRecord` via the same `StorageAdapter` the Python pipeline writes through — one source of truth, no separate sync step to go stale.

## Never show simulated revenue as real
`estimate_revenue()`'s output always renders with an `ESTIMATED` badge and a visible formula tooltip (`views × RPM / 1000`, with the RPM value shown) — this satisfies the mission's explicit "do not show simulated revenue unless explicitly labeled as a scenario model" requirement structurally, not just by convention.
