# Cost Model

## Sources
Every generation call already logs cost via `GenerationLog` ([`youtube/v2/providers.py`](../../youtube/v2/providers.py)) — script generation (OpenAI), voice synthesis (ElevenLabs-or-gTTS). Footage cost is $0 for the default free-tier-first path (Pexels/Pixabay/code-generated/screen-recording — confirmed the actual production reality, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)) and only nonzero if `V2_AI_FOOTAGE` is explicitly enabled.

## Aggregation (implemented — `youtube/v2/cost.py`)
```python
def aggregate_video_cost(logs: list[GenerationLog]) -> VideoCostSummary
def cost_per_accepted_video(costs: list[VideoCostSummary], accepted_count: int) -> float
def cost_per_1000_views(total_cost: float, total_views: float) -> Optional[float]
def cost_per_subscriber(total_cost: float, subscribers_gained: int) -> Optional[float]
```
`cost_per_1000_views` and `cost_per_subscriber` both return `None` (not a fabricated number) when the denominator is zero or when the views/subscriber data itself carries a non-`live`/`measured_zero` `DataState` — cost-efficiency metrics inherit the same truth model as the performance data they're divided by.

## Reliability patterns (implemented across the v2 modules already built)
- **Retries with bounded exponential backoff**: `OpenAIScriptProvider` (`youtube/v2/providers.py`), matching the existing `MAX_RETRIES=3` pattern already in `generate_script.py` — extended, not replacing.
- **Idempotent upload**: check `VideoRecord.youtube_video_id` before uploading (spec in [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md); implementation lands with the upload-step integration in a follow-up PR, since it touches the live `upload_youtube.py` path this PR deliberately doesn't modify — see [MIGRATION_PLAN.md](MIGRATION_PLAN.md)).
- **Timeouts**: preserved from the existing codebase (`REQUEST_TIMEOUT` already set on every current provider call).
- **Circuit breaker**: 3 consecutive same-provider failures within a run skip that provider for the rest of the run (spec, [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md)).
- **Dead-letter state**: a rejected `VideoRecord` persists with `upload_status="rejected"` rather than vanishing (enabled by the durable data model, [DATA_MODEL.md](DATA_MODEL.md) — this alone fixes the current system's confirmed "ephemeral GitHub Actions log" failure mode).
- **Provider fallback discipline**: if free-tier + code-generated options are all exhausted and `V2_AI_FOOTAGE` is off, hold the upload rather than publish with a missing/degraded scene.

## Budget guardrails
`COST_MODEL.md`'s numbers feed the Stage C cadence-promotion criterion "cost per accepted video within budget" ([V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md#cadence-rollout)) — a channel cannot be promoted to 2×/day cadence purely on quality/retention grounds if its cost-per-video has also doubled, since that's a real, measured tradeoff the mission requires be visible before scaling.
