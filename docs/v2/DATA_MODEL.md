# Data Model

Implementation: [`youtube/v2/schema.py`](../../youtube/v2/schema.py) (Python, pipeline-side, source of truth) and [`web/lib/pipeline/v2/schema.ts`](../../web/lib/pipeline/v2/schema.ts) (TypeScript, dashboard-side, Zod mirror). As of this pass, the TS mirror covers every Python record type: `MetricValue`, `VideoRecord` (including all v2 lineage fields), `SceneRecord`, `AssetRecord` (including lineage), `PerformanceSnapshot`, `ExperimentRecord`, `UploadIntent`, plus the pre-existing `DataState`/`LabeledMetric`/`VisualHealth`/`AnalyticsCompleteness`/`ContentQueueItem`/`Alert`. Per-record `SCHEMA_VERSIONS` in the TS file is checked against Python's `CURRENT_VERSIONS` by a literal-comparison parity test in `web/lib/pipeline/v2/__tests__/schema.test.ts` — the same cross-language literal-comparison pattern already used for `DataState`. **Verification status**: written and manually reviewed for correctness against `schema.py`, but not yet run through `vitest` — local `npm install` fails with a corrupted global npm installation (`MODULE_NOT_FOUND` on `@npmcli/installed-package-contents`, confirmed by a direct `npx vitest run` attempt), which is exactly the problem the Phase 8 GitHub Actions CI workflow exists to route around. Treat these TS additions as unverified-by-execution until that CI run is green. Storage: [`youtube/v2/storage.py`](../../youtube/v2/storage.py).

This document was rewritten in the parity-audit pass to match the actual current code exactly — the original version predated the hardening pass and described `PerformanceSnapshot`'s ad-hoc field-pairing pattern, a single global `SCHEMA_VERSION`, no lineage fields, no `UploadIntent`, and a `StorageAdapter` method (`find_assets_by_perceptual_hash`) that was never actually implemented. See [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md) for the full list of what changed and why.

## Why this replaces the current approach

Today's durable state is two append-only files (`pipeline_log.jsonl`, `pending_ab_tests.json`) committed to git by a GitHub Actions job, plus a per-run-ephemeral `analytics_{channel}.json` that never actually persists (confirmed, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §3). Neither is queryable, versioned, or capable of representing "we don't know" distinctly from "we know it's zero." V2 replaces this with typed, versioned records in the already-provisioned Upstash Redis (confirmed live), behind a storage adapter so the backing store can change later without touching business logic.

## Schema evolution — per-type versioning + migrations

Every record type has its **own** schema version constant (not one shared global), and a migration registry lets old persisted records evolve forward:

```python
VIDEO_RECORD_SCHEMA_VERSION = 2
SCENE_RECORD_SCHEMA_VERSION = 1
ASSET_RECORD_SCHEMA_VERSION = 2
PERFORMANCE_SNAPSHOT_SCHEMA_VERSION = 2
EXPERIMENT_RECORD_SCHEMA_VERSION = 1
UPLOAD_INTENT_SCHEMA_VERSION = 1

def migrate_record(record_type: str, data: dict, target_version: int | None = None) -> dict:
    ...  # walks v(n) -> v(n+1) via MIGRATIONS[record_type][n+1], raising if a step is missing
```

`migrate_record()` is called automatically inside `storage.py`'s deserialization functions (`_dict_to_video`, `_dict_to_asset`, `_dict_to_snapshot`) — a caller reading an old-version record never has to think about migration explicitly. Tested with a real integration case: a hand-written v1 `PerformanceSnapshot` dict written directly to `LocalFileStorageAdapter`'s NDJSON file, then read back through the real adapter and confirmed to arrive as a valid, current-version object (`tests/v2/test_storage.py::test_old_v1_snapshot_dict_deserializes_via_migration`).

## The data-state truth model

Every measured or estimated value in the system carries one of these states:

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

### `MetricValue` — the uniform wrapper (replaces the old ad-hoc pairing pattern)

The original build paired a `DataState` with exactly 3 of `PerformanceSnapshot`'s 11 metrics (`views`/`views_state`, `shown_in_feed`/`shown_in_feed_state`, `viewed_vs_swiped`/`viewed_vs_swiped_state`) via a bespoke suffix convention — the other 8 metrics were bare, untracked numbers. The hardening pass replaced that gap with one reusable type, applied to everything that didn't already have the (still-preserved, still-tested) suffix pattern:

```python
@dataclass
class MetricValue:
    value: float | None
    state: DataState
    measured_at: datetime          # lets different metrics on the same record reflect different fetch times
    source: str | None
    confidence: float | None       # only meaningful (and only allowed) when state == ESTIMATED
```
Convenience constructors: `MetricValue.unavailable()`, `MetricValue.live(value)`, `MetricValue.estimated(value, confidence)`. Self-validates on construction (`__post_init__` calls the same `_require_state_pair` logic the original 3-field pattern used).

**Enforcement rule**: any function returning a numeric metric returns a value paired with its state, never a bare number — the direct fix for `web/lib/pipeline/index.ts:65`'s `run.views ?? 200`.

## VIDEO_RECORD

```python
@dataclass
class VideoRecord:
    video_id: str
    channel: Literal["finance", "tech", "luxury"]
    title: str
    publication_time: datetime | None
    format_id: str
    topic_id: str
    topic_cluster: str
    question: str
    evidence_type: str
    proof_asset: str | None
    hook_id: str
    hook_type: str
    script_version: int
    prompt_version: str
    model_provider: str
    model_name: str
    voice_provider: str
    voice_id: str | None
    duration_seconds: float
    word_count: int
    scene_count: int
    cta_type: Literal["subscribe", "tool", "affiliate", "none"]
    affiliate_id: str | None
    monetization_mode: Literal["growth_priority", "affiliate_priority"]  # defaults growth_priority — see AFFILIATE_AND_REFERRAL_POLICY.md
    upload_status: Literal["draft", "pending_review", "approved", "rejected", "queued", "uploaded", "upload_failed"]
    analytics_status: DataState
    youtube_video_id: str | None
    created_at: datetime
    updated_at: datetime

    # Pipeline lineage — added in the hardening pass, all optional/additive:
    pipeline_run_id: str | None        # which GitHub Actions run produced this
    experiment_id: str | None          # links to ExperimentRecord.experiment_id, if applicable
    revision_id: str | None            # increments on regeneration after rejection
    parent_video_id: str | None        # set when this is a revision of an earlier rejected video
    generation_id: str                 # one generation attempt, always set (auto-generated)
    upload_attempt_id: str | None      # set at upload time
    content_fingerprint: str | None    # hash of (script + scene plan) — see youtube/v2/idempotency.py
    idempotency_key: str | None        # see youtube/v2/idempotency.py

    schema_version: int  # = 2
```

## SCENE_RECORD
```python
@dataclass
class SceneRecord:
    scene_id: str
    video_id: str
    narration_start: float
    narration_end: float
    purpose: str
    visual_subject: str
    visual_action: str
    media_type: Literal["motion_graphic","chart","diagram","generated_still","ai_video",
                         "licensed_stock","screen_recording","screenshot","typography","branded_component"]
    source_asset_ids: list[str]
    search_query: str | None
    generation_prompt: str | None
    negative_prompt: str | None
    expected_duration: float
    semantic_relevance_score: float | None
    novelty_score: float | None
    transition_reason: str
    schema_version: int  # = 1, unchanged since the original build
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
    file_hash: str
    perceptual_hashes: list[str]
    embedding_reference: str | None
    channel: str
    visual_archetype: str
    first_used_at: datetime
    last_used_at: datetime
    use_count: int
    cooldown_until: datetime | None
    license_metadata: dict
    generation_prompt_version: str | None

    # Asset lineage — added in the hardening pass:
    license_status: Literal["confirmed_free", "confirmed_licensed", "pending_verification", "unknown"]  # defaults "unknown" — conservative, never assumes rights it hasn't verified
    commercial_rights: bool             # defaults False
    verification_timestamp: datetime | None
    provider_metadata: dict             # raw provider response fields worth keeping (photographer, license URL, etc.)
    videos_used_in: list[str]           # the actual reuse history (VideoRecord.video_id list) — previously only a bare use_count existed
    cooldown_history: list[dict]        # [{"started_at": iso, "ended_at": iso, "reason": "..."}]

    schema_version: int  # = 2
```
`record_reuse(video_id)` is a method on `AssetRecord`, not a free function — it appends to `videos_used_in` and recomputes `use_count = len(videos_used_in)` together, so the two can never drift apart (a real bug class the method exists specifically to make impossible).

## PERFORMANCE_SNAPSHOT
```python
@dataclass
class PerformanceSnapshot:
    video_id: str
    hours_since_publish: float
    source: str
    status: DataState
    views: float | None
    views_state: DataState
    shown_in_feed: float | None
    shown_in_feed_state: DataState
    viewed_vs_swiped: float | None
    viewed_vs_swiped_state: DataState

    # Upgraded in the hardening pass from bare Optional[float]/[int] to
    # MetricValue — these previously had NO state tracking at all:
    average_view_duration: MetricValue | None
    average_percentage_viewed: MetricValue | None
    completion_rate: MetricValue | None
    estimated_rewatch_rate: MetricValue | None
    likes: MetricValue | None
    comments: MetricValue | None
    shares: MetricValue | None
    subscribers_gained: MetricValue | None

    traffic_sources: dict[str, float] | None
    captured_at: datetime
    schema_version: int  # = 2
```
Captured at the fixed horizons specified in the mission (1h/6h/24h/72h/7d/30d) — see [ANALYTICS_AND_EXPERIMENTATION.md](ANALYTICS_AND_EXPERIMENTATION.md).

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
    changed_variable: str              # exactly one variable per experiment — enforced in __post_init__
    success_metrics: list[str]
    minimum_sample: int
    result: Literal["pending","promote","continue_testing","revise","cool_down","retire"] | None
    confidence: float | None
    decision: str | None
    schema_version: int  # = 1, unchanged
```

## UPLOAD_INTENT — added in the hardening pass, previously undocumented entirely

```python
@dataclass
class UploadIntent:
    video_id: str
    idempotency_key: str
    channel: str
    upload_intent_id: str
    status: Literal["in_progress", "succeeded", "failed"]
    attempt_count: int
    youtube_video_id: str | None
    last_error: str | None
    started_at: datetime
    updated_at: datetime
    schema_version: int  # = 1
```
See [`youtube/v2/idempotency.py`](../../youtube/v2/idempotency.py) for the full reconciliation logic (`should_attempt_upload`, `begin_upload_attempt`, `complete_upload_attempt`) and [`CANARY_RUNBOOK.md`](CANARY_RUNBOOK.md) for how this wires into the real upload path.

## Storage adapter

```python
class StorageAdapter(Protocol):
    def put_video(self, record: VideoRecord) -> None: ...
    def get_video(self, video_id: str) -> VideoRecord | None: ...
    def query_videos(self, channel: str, **filters) -> list[VideoRecord]: ...
    def put_scene(self, record: SceneRecord) -> None: ...
    def get_scenes_for_video(self, video_id: str) -> list[SceneRecord]: ...
    def put_asset(self, record: AssetRecord) -> None: ...
    def get_asset(self, asset_id: str) -> AssetRecord | None: ...
    def find_assets_by_hash(self, file_hash: str) -> list[AssetRecord]: ...
    def find_assets_by_channel(self, channel: str) -> list[AssetRecord]: ...
    def put_performance_snapshot(self, record: PerformanceSnapshot) -> None: ...
    def get_performance_history(self, video_id: str) -> list[PerformanceSnapshot]: ...
    def put_experiment(self, record: ExperimentRecord) -> None: ...
    def get_experiments(self, channel: str) -> list[ExperimentRecord]: ...
    def get_recent_topics(self, channel: str, cluster: str, within_days: int) -> list[str]: ...
    def get_recent_hooks(self, channel: str, within_days: int) -> list[str]: ...
    def put_upload_intent(self, record: UploadIntent) -> None: ...
    def get_upload_intent_by_key(self, idempotency_key: str) -> UploadIntent | None: ...
```

**Correction to the original spec draft**: it listed a `find_assets_by_perceptual_hash(phash, max_distance)` method that was never actually implemented — perceptual-hash duplicate matching happens in `visual.py`'s `check_for_duplicate()`, which takes a list of existing `AssetRecord`s (typically from `find_assets_by_channel()`) and does the Hamming-distance comparison in application code, not as a storage-layer query. This is a real, documented scaling limitation (linear scan, not indexed — [`ARCHITECTURE_REVIEW.md`](ARCHITECTURE_REVIEW.md) finding #4), not a missing-but-planned method; the doc previously implied it existed when it never did.

Two implementations ship:
- **`RedisStorageAdapter`** — uses the already-provisioned Upstash Redis via the `upstash-redis` Python client. Records stored as JSON under namespaced keys (`v2:video:{id}`, `v2:scene:{id}`, `v2:upload_intent:{idempotency_key}`, etc.) plus secondary index sets for querying.
- **`LocalFileStorageAdapter`** — newline-delimited JSON on local disk. Used by tests and `DRY_RUN` mode.

The adapter is chosen by `STORAGE_BACKEND` env var (`redis` default, `local` for tests/dry-run).

## Migration note
Additive — none of today's files (`pipeline_log.jsonl`, `pending_ab_tests.json`) are deleted or stop being written during migration. See [MIGRATION_PLAN.md](MIGRATION_PLAN.md).
