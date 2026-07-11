# Data Model

Implementation: [`youtube/v2/schema.py`](../../youtube/v2/schema.py) (Python, pipeline-side, source of truth) and [`web/lib/pipeline/v2/schema.ts`](../../web/lib/pipeline/v2/schema.ts) (TypeScript, dashboard-side, Zod mirror). Storage: [`youtube/v2/storage.py`](../../youtube/v2/storage.py).

## Why this replaces the current approach

Today's durable state is two append-only files (`pipeline_log.jsonl`, `pending_ab_tests.json`) committed to git by a GitHub Actions job, plus a per-run-ephemeral `analytics_{channel}.json` that never actually persists (confirmed, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §3). Neither is queryable, versioned, or capable of representing "we don't know" distinctly from "we know it's zero." V2 replaces this with typed, versioned records in the already-provisioned Upstash Redis (confirmed live), behind a storage adapter so the backing store can change later without touching business logic.

## The data-state truth model (Phase 1's foundational fix)

Every measured or estimated value in the system carries one of these states — this enum is the single most important type in V2, because it's what makes "never treat an API failure as zero views" enforceable in code rather than just in a guideline:

```python
class DataState(str, Enum):
    LIVE = "live"                  # Successfully fetched just now from the authoritative source
    MEASURED_ZERO = "measured_zero"  # Successfully fetched; the real value is zero
    UNAVAILABLE = "unavailable"    # Source doesn't expose this data (e.g. Studio Analytics tab not queried)
    API_ERROR = "api_error"        # Fetch attempted, failed (network/5xx/malformed response)
    UNAUTHORIZED = "unauthorized"  # Fetch attempted, failed on auth (expired/invalid/revoked credential)
    STALE = "stale"                # Last successful fetch is older than the metric's freshness window
    ESTIMATED = "estimated"        # Derived via a formula, not measured — formula must be attached
    PLACEHOLDER = "placeholder"    # Hardcoded/example value — must never appear outside dev/test
```

**Enforcement rule, not just documentation**: any function that returns a numeric metric returns `tuple[float | None, DataState]`, never a bare number. `web/lib/pipeline/index.ts:65`'s `run.views ?? 200` — a bare number silently standing in for "unknown" — is exactly the pattern this type eliminates; it cannot compile against the V2 schema because there is no bare-number field left to default.

## VIDEO_RECORD

```python
@dataclass
class VideoRecord:
    video_id: str                      # our internal ID, assigned at generation time (UUID) — youtube_video_id is separate, assigned after upload
    channel: Literal["finance", "tech", "luxury"]
    title: str
    publication_time: datetime | None  # None until actually published
    format_id: str                     # references a Format in CHANNEL_STRATEGIES.md (e.g. "finance.math_behind")
    topic_id: str
    topic_cluster: str                 # coarser grouping for cooldown purposes, e.g. "luxury.50k_hotel_room"
    question: str                      # the central question this video answers (Evidence Engine output)
    evidence_type: str                 # "calculation" | "demonstration" | "factual_claim"
    proof_asset: str | None            # reference to the specific evidence artifact (calc sheet, demo recording, source citation)
    hook_id: str
    hook_type: str
    script_version: int
    prompt_version: str                # which prompt template + version generated this
    model_provider: str                # "openai" | "anthropic" | ...
    model_name: str                    # "gpt-4o" etc.
    voice_provider: str                # "elevenlabs" | "gtts"
    voice_id: str | None
    duration_seconds: float
    word_count: int
    scene_count: int
    cta_type: Literal["subscribe", "tool", "affiliate", "none"]
    affiliate_id: str | None
    monetization_mode: Literal["growth_priority", "affiliate_priority"]
    upload_status: Literal["draft", "pending_review", "approved", "rejected", "queued", "uploaded", "upload_failed"]
    analytics_status: DataState
    youtube_video_id: str | None
    created_at: datetime
    updated_at: datetime
```

## SCENE_RECORD
```python
@dataclass
class SceneRecord:
    scene_id: str
    video_id: str
    narration_start: float
    narration_end: float
    purpose: str                       # "hook" | "proof" | "explanation" | "cta" | ...
    visual_subject: str
    visual_action: str
    media_type: Literal["motion_graphic","chart","diagram","generated_still","ai_video",
                         "licensed_stock","screen_recording","screenshot","typography","branded_component"]
    source_asset_ids: list[str]
    search_query: str | None           # for stock-sourced scenes
    generation_prompt: str | None      # for generated scenes
    negative_prompt: str | None
    expected_duration: float
    semantic_relevance_score: float | None
    novelty_score: float | None
    transition_reason: str
```

## ASSET_RECORD
```python
@dataclass
class AssetRecord:
    asset_id: str
    source_provider: Literal["pexels","pixabay","generated","screen_recording","branded_component","kling"]
    source_url: str | None
    provider_asset_id: str | None
    local_path_or_storage_key: str
    file_hash: str                     # sha256 of the file
    perceptual_hashes: list[str]       # dHash at multiple sample points
    embedding_reference: str | None
    channel: str
    visual_archetype: str              # e.g. "hotel_room_interior", "app_ui_screenshot"
    first_used_at: datetime
    last_used_at: datetime
    use_count: int
    cooldown_until: datetime | None
    license_metadata: dict             # {"license": "pexels_free", "attribution_required": false, ...}
    generation_prompt_version: str | None
```

## PERFORMANCE_SNAPSHOT
```python
@dataclass
class PerformanceSnapshot:
    video_id: str
    captured_at: datetime
    hours_since_publish: float
    views: float | None
    views_state: DataState
    shown_in_feed: float | None
    shown_in_feed_state: DataState
    viewed_vs_swiped: float | None
    viewed_vs_swiped_state: DataState
    average_view_duration: float | None
    average_percentage_viewed: float | None
    completion_rate: float | None
    estimated_rewatch_rate: float | None
    likes: int | None
    comments: int | None
    shares: int | None
    subscribers_gained: int | None
    traffic_sources: dict[str, float] | None
    status: DataState                  # overall snapshot status
    source: str                        # "youtube_studio_content_table" | "youtube_studio_analytics_tab" | "youtube_data_api" | ...
```
Captured at the fixed horizons specified in the mission (1h/6h/24h/72h/7d/30d) — see [ANALYTICS_AND_EXPERIMENTATION.md](ANALYTICS_AND_EXPERIMENTATION.md) for the capture schedule and normalization rules.

## EXPERIMENT_RECORD
```python
@dataclass
class ExperimentRecord:
    experiment_id: str
    channel: str
    hypothesis: str
    control_format: str
    treatment_format: str
    start_date: datetime
    end_date: datetime | None
    changed_variable: str              # exactly one variable per experiment
    success_metrics: list[str]
    minimum_sample: int
    result: Literal["pending","promote","continue_testing","revise","cool_down","retire"] | None
    confidence: float | None
    decision: str | None
```

## Storage adapter

```python
class StorageAdapter(Protocol):
    def put_video(self, record: VideoRecord) -> None: ...
    def get_video(self, video_id: str) -> VideoRecord | None: ...
    def query_videos(self, channel: str, **filters) -> list[VideoRecord]: ...
    def put_scene(self, record: SceneRecord) -> None: ...
    def put_asset(self, record: AssetRecord) -> None: ...
    def find_assets_by_hash(self, file_hash: str) -> list[AssetRecord]: ...
    def find_assets_by_perceptual_hash(self, phash: str, max_distance: int) -> list[AssetRecord]: ...
    def put_performance_snapshot(self, record: PerformanceSnapshot) -> None: ...
    def get_performance_history(self, video_id: str) -> list[PerformanceSnapshot]: ...
    def put_experiment(self, record: ExperimentRecord) -> None: ...
    def get_recent_topics(self, channel: str, cluster: str, within_days: int) -> list[str]: ...
```

Two implementations ship in this PR:
- **`RedisStorageAdapter`** (`youtube/v2/storage.py`) — uses the already-provisioned Upstash Redis (`UPSTASH_REDIS_REST_URL`/`TOKEN`, confirmed live in [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)) via the `upstash-redis` Python client. Records stored as JSON under namespaced keys (`v2:video:{id}`, `v2:scene:{id}`, etc.) plus secondary index sets (`v2:videos:by_channel:{channel}`, `v2:assets:by_hash:{hash}`) for querying, since Redis has no native query engine.
- **`LocalFileStorageAdapter`** (`youtube/v2/storage.py`) — writes newline-delimited JSON to a local directory. Used by tests and `DRY_RUN` mode so nothing requires live Redis credentials to validate the pipeline logic.

The adapter is chosen by `STORAGE_BACKEND` env var (`redis` default, `local` for tests/dry-run) — swapping to Postgres later means writing one new class against the same `StorageAdapter` protocol, touching nothing else.

## Migration note
This is additive — none of today's files (`pipeline_log.jsonl`, `pending_ab_tests.json`) are deleted or stop being written during migration. See [MIGRATION_PLAN.md](MIGRATION_PLAN.md) for the compatibility layer that keeps both writing until V2 is proven.
