# Analytics and Experimentation

## Capture schedule
`PerformanceSnapshot` rows ([DATA_MODEL.md](DATA_MODEL.md)) captured at 1h / 6h / 24h / 72h / 7d / 30d post-publish, each carrying its own `DataState` per metric — never a single "current" number overwriting history, unlike the current dashboard's live-only view.

## What's captured, and what's confirmed available today
Views, shown-in-feed, viewed-vs-swiped, average view duration, average % viewed, completion, rewatch proxy, likes, shares, comments, subscribers gained, returning viewers, traffic source, geography, affiliate clicks/conversions, revenue — the full mission list. **Confirmed in this session** ([docs/audits/YOUTUBE_PERFORMANCE_AUDIT.md](../audits/YOUTUBE_PERFORMANCE_AUDIT.md)): only view/comment/date/duration counts were pulled at audit time from the Studio Content table; impressions, CTR, retention curves, and demographics require the per-video Studio Analytics tab, not yet integrated. Every snapshot field this isn't wired up for carries `DataState.UNAVAILABLE`, not a guess.

## Normalization (implemented — `youtube/v2/experiments.py`)
Raw view counts are never compared directly across channels, ages, or formats — the audit's own headline finding (Luxury outperforming Finance/Tech by ~60x on identical infrastructure) is exactly the trap naive comparison falls into. `normalize_performance()` computes a channel-relative z-score: `(value - channel_rolling_mean) / channel_rolling_stddev`, so a Finance format is judged against Finance's own baseline, never against Luxury's.

## Promote / continue / revise / cool down / retire

Implemented as a real, testable decision function (`decide_experiment_outcome()`), not a placeholder:

```
if sample_size < minimum_sample:            -> "continue_testing"
elif treatment normalized-score significantly
     better than control (see stats below):  -> "promote"
elif treatment significantly worse:           -> "revise" (or "retire" if repeated failure)
else (no significant difference):              -> "cool_down"
```

**"Significantly" is a real statistical test, not a vibe**: a two-sample z-test on the normalized performance scores (implemented with only stdlib `statistics` + `math`, no new dependency), requiring both a minimum sample size (`ExperimentRecord.minimum_sample`, channel-configurable) and p < 0.05 before declaring a winner. This directly satisfies "use robust statistics, do not overfit to one breakout video" — a single 1,125-view Luxury outlier cannot promote a format on its own; it needs a large enough, consistent sample.

## Guardrails enforced in code, not just policy
- `ExperimentRecord.changed_variable` is validated (in `youtube/v2/schema.py`) to name exactly one variable — no confounded multi-variable experiments.
- `decide_experiment_outcome()` takes `channel` as a required parameter and only ever compares a channel's data against its own history — there is no code path that lets Luxury's distribution influence a Finance or Tech decision (guardrail #13/#14).
- Automatic behavior changes are gated on `result in ("promote",)` **and** a separate `min_confidence` threshold **and** `HUMAN_APPROVAL_REQUIRED` — even a statistically valid "promote" doesn't silently rewrite production topic weights during Stage A.
