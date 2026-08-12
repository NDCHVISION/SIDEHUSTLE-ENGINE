"""
youtube/v2/schema.py
Durable, versioned record types for the NDCH Media Engine V2.

Design rules (see docs/v2/DATA_MODEL.md):
  - Every measured/estimated numeric field is paired with a DataState,
    via the reusable MetricValue wrapper (see docs/v2/ARCHITECTURE_REVIEW.md
    finding #1 — earlier only 3 of PerformanceSnapshot's 11 metrics had
    this; now all of them do).
  - No field defaults to a magic number standing in for "unknown"
    (this is the direct fix for web/lib/pipeline/index.ts:65's `views ?? 200`
    and dashboard/earnings_tracker.py's hardcoded `avg_views_per_video = 200`).
  - Every record type is independently schema-versioned, with a migration
    registry (see MIGRATIONS below) so old persisted records can evolve
    forward instead of breaking deserialization.
  - Plain stdlib dataclasses — no new required dependency for the schema itself.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Literal, Optional

# Per-record-type schema versions. Bumped independently — a change to
# PerformanceSnapshot's shape doesn't force a version bump on VideoRecord.
VIDEO_RECORD_SCHEMA_VERSION = 2
SCENE_RECORD_SCHEMA_VERSION = 1
ASSET_RECORD_SCHEMA_VERSION = 3
PERFORMANCE_SNAPSHOT_SCHEMA_VERSION = 2
EXPERIMENT_RECORD_SCHEMA_VERSION = 1


# ---------------------------------------------------------------------------
# Data-state truth model
# ---------------------------------------------------------------------------

class DataState(str, Enum):
    LIVE = "live"                      # Fetched successfully, right now, from the authoritative source
    MEASURED_ZERO = "measured_zero"    # Fetched successfully; the real value is zero
    UNAVAILABLE = "unavailable"        # The source doesn't expose this data at our current access level
    API_ERROR = "api_error"            # Fetch attempted, failed (network/5xx/malformed response)
    UNAUTHORIZED = "unauthorized"      # Fetch attempted, failed on auth (expired/invalid/revoked credential)
    STALE = "stale"                    # Last successful fetch is older than the metric's freshness window
    ESTIMATED = "estimated"            # Derived via a formula, not measured — formula must be attached
    PLACEHOLDER = "placeholder"        # Hardcoded/example value — must never appear outside dev/test


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class SchemaError(ValueError):
    """Raised when a record fails a structural or state-consistency check."""


def _require_state_pair(value: Optional[float], state: DataState, field_name: str) -> None:
    """A metric value and its DataState must never contradict each other."""
    if state in (DataState.LIVE, DataState.MEASURED_ZERO, DataState.ESTIMATED) and value is None:
        raise SchemaError(f"{field_name}: state={state.value} requires a non-null value")
    if state in (
        DataState.UNAVAILABLE, DataState.API_ERROR, DataState.UNAUTHORIZED, DataState.PLACEHOLDER,
    ) and value is not None:
        raise SchemaError(
            f"{field_name}: state={state.value} must not carry a numeric value "
            f"(got {value!r}) — this is exactly the bug this schema exists to prevent"
        )
    if state == DataState.MEASURED_ZERO and value != 0:
        raise SchemaError(f"{field_name}: state=measured_zero but value={value!r} is not zero")


@dataclass
class MetricValue:
    """
    General-purpose wrapper for any measured/estimated number, used
    uniformly instead of the old ad-hoc `field` + `field_state` pairing
    pattern (which only ever covered 3 of PerformanceSnapshot's 11
    metrics — docs/v2/ARCHITECTURE_REVIEW.md finding #1).

    measured_at lets different metrics on the same record reflect
    different fetch times (e.g. views from the Content table at T1,
    retention from the Analytics tab at T2) instead of one snapshot-level
    timestamp standing in for everything.

    confidence is optional and only meaningful for ESTIMATED values — it
    is NOT a substitute for DataState; a LIVE value doesn't need a
    confidence score because it isn't an estimate.
    """
    value: Optional[float]
    state: DataState
    measured_at: datetime = field(default_factory=now_utc)
    source: Optional[str] = None
    confidence: Optional[float] = None

    def __post_init__(self) -> None:
        _require_state_pair(self.value, self.state, "MetricValue.value")
        if self.confidence is not None and self.state != DataState.ESTIMATED:
            raise SchemaError(
                f"MetricValue.confidence is only meaningful when state=estimated "
                f"(got state={self.state.value}, confidence={self.confidence!r})"
            )
        if self.confidence is not None and not (0.0 <= self.confidence <= 1.0):
            raise SchemaError(f"MetricValue.confidence must be in [0.0, 1.0], got {self.confidence!r}")

    @staticmethod
    def unavailable(source: Optional[str] = None) -> "MetricValue":
        return MetricValue(value=None, state=DataState.UNAVAILABLE, source=source)

    @staticmethod
    def live(value: float, source: Optional[str] = None) -> "MetricValue":
        return MetricValue(value=value, state=DataState.LIVE, source=source)

    @staticmethod
    def estimated(value: float, confidence: float, source: Optional[str] = None) -> "MetricValue":
        return MetricValue(value=value, state=DataState.ESTIMATED, confidence=confidence, source=source)


# ---------------------------------------------------------------------------
# VIDEO_RECORD
# ---------------------------------------------------------------------------

@dataclass
class VideoRecord:
    channel: Literal["finance", "tech", "luxury"]
    title: str
    format_id: str
    topic_id: str
    topic_cluster: str
    question: str
    evidence_type: Literal["calculation", "demonstration", "factual_claim"]
    hook_id: str
    hook_type: str
    prompt_version: str
    model_provider: str
    model_name: str
    voice_provider: Literal["elevenlabs", "gtts"]
    duration_seconds: float
    word_count: int
    scene_count: int
    cta_type: Literal["subscribe", "tool", "affiliate", "none"] = "subscribe"
    monetization_mode: Literal["growth_priority", "affiliate_priority"] = "growth_priority"
    video_id: str = field(default_factory=lambda: new_id("vid"))
    publication_time: Optional[datetime] = None
    proof_asset: Optional[str] = None
    script_version: int = 1
    voice_id: Optional[str] = None
    affiliate_id: Optional[str] = None
    upload_status: Literal[
        "draft", "pending_review", "approved", "rejected", "queued", "uploaded", "upload_failed"
    ] = "draft"
    analytics_status: DataState = DataState.UNAVAILABLE
    youtube_video_id: Optional[str] = None
    created_at: datetime = field(default_factory=now_utc)
    updated_at: datetime = field(default_factory=now_utc)

    # ── Pipeline lineage (added in v2, docs/v2/ARCHITECTURE_REVIEW.md Phase 2) ──
    # All optional/additive — a v1 record deserializes fine with these unset.
    pipeline_run_id: Optional[str] = None      # which GitHub Actions run produced this
    experiment_id: Optional[str] = None        # links to ExperimentRecord.experiment_id, if this video is part of one
    revision_id: Optional[str] = None          # increments if the video is regenerated/revised after rejection
    parent_video_id: Optional[str] = None      # set when this is a revision of an earlier rejected video
    generation_id: str = field(default_factory=lambda: new_id("gen"))  # one generation attempt
    upload_attempt_id: Optional[str] = None    # set at upload time; see youtube/v2/idempotency.py
    content_fingerprint: Optional[str] = None  # hash of (script + scene plan) — detects "is this the same content again"
    idempotency_key: Optional[str] = None      # see youtube/v2/idempotency.py

    schema_version: int = VIDEO_RECORD_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# SCENE_RECORD
# ---------------------------------------------------------------------------

MediaType = Literal[
    "motion_graphic", "chart", "diagram", "generated_still", "ai_video",
    "licensed_stock", "screen_recording", "screenshot", "typography", "branded_component",
]


@dataclass
class SceneRecord:
    video_id: str
    narration_start: float
    narration_end: float
    purpose: str
    visual_subject: str
    visual_action: str
    media_type: MediaType
    expected_duration: float
    transition_reason: str
    scene_id: str = field(default_factory=lambda: new_id("scn"))
    source_asset_ids: list[str] = field(default_factory=list)
    search_query: Optional[str] = None
    generation_prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    semantic_relevance_score: Optional[float] = None
    novelty_score: Optional[float] = None
    # Director output (docs/v2/VISUAL_SOURCING_POLICY.md) — the full
    # VisualSourceStrategy for this scene (primary/secondary/fallback
    # source, search_intent, search_queries, exclusions, ranking_criteria,
    # cache_policy), stored as a plain dict for the same reason
    # AssetRecord.provider_metadata is a dict: additive, no new nested
    # dataclass to keep in sync with (de)serialization. None for any
    # scene the Director hasn't been run for (dry_run.py stub mode, or
    # code predating this field).
    visual_source_strategy: Optional[dict[str, Any]] = None
    # Coarse category ("hook"/"proof"/"explanation"/"reset"/"payoff"/
    # "brand_close") for scenes whose `purpose` carries a finer editorial
    # label (e.g. "HOOK_HYBRID", "PROOF_GRAPHIC") — additive, attention-
    # architecture pass. None for every existing/legacy scene, whose
    # `purpose` IS already the coarse value load-bearing code branches on.
    purpose_family: Optional[str] = None
    # Local path to the resolved BACKGROUND layer's asset, for hybrid
    # scenes only (source_asset_ids holds the foreground/graphic layer in
    # that case). None for every non-hybrid scene.
    background_asset_id: Optional[str] = None
    schema_version: int = SCENE_RECORD_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# ASSET_RECORD
# ---------------------------------------------------------------------------

AssetSource = Literal[
    "pexels", "pixabay", "generated", "screen_recording", "branded_component", "kling",
]

LicenseStatus = Literal["confirmed_free", "confirmed_licensed", "pending_verification", "unknown"]


@dataclass
class AssetRecord:
    source_provider: AssetSource
    local_path_or_storage_key: str
    file_hash: str
    channel: str
    visual_archetype: str
    asset_id: str = field(default_factory=lambda: new_id("ast"))
    source_url: Optional[str] = None
    provider_asset_id: Optional[str] = None
    perceptual_hashes: list[str] = field(default_factory=list)
    embedding_reference: Optional[str] = None
    first_used_at: datetime = field(default_factory=now_utc)
    last_used_at: datetime = field(default_factory=now_utc)
    use_count: int = 1
    cooldown_until: Optional[datetime] = None
    license_metadata: dict[str, Any] = field(default_factory=dict)
    generation_prompt_version: Optional[str] = None

    # ── Asset lineage (added in v2) ──────────────────────────────────────
    license_status: LicenseStatus = "unknown"
    commercial_rights: bool = False
    verification_timestamp: Optional[datetime] = None
    provider_metadata: dict[str, Any] = field(default_factory=dict)  # raw provider response fields worth keeping (photographer, license URL, etc.)
    videos_used_in: list[str] = field(default_factory=list)          # VideoRecord.video_id history — the actual "reuse history," not just a count
    cooldown_history: list[dict[str, str]] = field(default_factory=list)  # [{"started_at": iso, "ended_at": iso, "reason": "..."}]

    # ── Footage-approval pool (added in v3, production-throughput fix
    # 2026-08-07) ──────────────────────────────────────────────────────
    # Before this, footage approval lived in a second, disconnected system
    # (youtube/v2/asset_qualification.py's local JSON registries, which
    # only ever existed on the ephemeral GitHub Actions runner disk) that
    # duplicated most of what AssetRecord already tracks (use_count,
    # last_used_at, cooldown_*) without ever persisting across runs. These
    # fields let asset_qualification.py write through THIS already-durable
    # Redis-backed record instead of maintaining a parallel store.
    roles: list[str] = field(default_factory=list)                   # SceneRecord.purpose values this asset is cleared for (e.g. "HOOK_HYBRID")
    approval_status: str = "machine_approved"                        # machine_approved | human_approved | review_required | human_rejected | expired
    rejection_reason: Optional[str] = None
    excluded_topic_ids: list[str] = field(default_factory=list)
    excluded_topic_clusters: list[str] = field(default_factory=list)
    visual_density_class: Optional[str] = None
    motion_class: Optional[str] = None
    crop_suitability: Optional[str] = None
    # The specific downloadable file variant a provider serves for this
    # asset_id, distinct from file_hash/perceptual_hashes above — a
    # provider can swap the underlying file behind the same page/asset ID
    # over time. A mismatch here forces requalification instead of
    # trusting a stale approval (see select_from_approved_pool()).
    media_variant_id: Optional[str] = None

    schema_version: int = ASSET_RECORD_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))

    def record_reuse(self, video_id: str) -> None:
        """Append to reuse history and bump use_count together, so they can never drift apart."""
        self.videos_used_in.append(video_id)
        self.use_count = len(self.videos_used_in)
        self.last_used_at = now_utc()


# ---------------------------------------------------------------------------
# PERFORMANCE_SNAPSHOT
# ---------------------------------------------------------------------------

@dataclass
class PerformanceSnapshot:
    video_id: str
    hours_since_publish: float
    source: str
    status: DataState
    views: Optional[float] = None
    views_state: DataState = DataState.UNAVAILABLE
    shown_in_feed: Optional[float] = None
    shown_in_feed_state: DataState = DataState.UNAVAILABLE
    viewed_vs_swiped: Optional[float] = None
    viewed_vs_swiped_state: DataState = DataState.UNAVAILABLE

    # ── Upgraded in v2 from bare Optional[float]/[int] to MetricValue —
    # these previously had NO state tracking at all (ARCHITECTURE_REVIEW.md
    # finding #1). None (not a MetricValue) still means "not attempted for
    # this snapshot," distinct from a MetricValue carrying UNAVAILABLE.
    average_view_duration: Optional[MetricValue] = None
    average_percentage_viewed: Optional[MetricValue] = None
    completion_rate: Optional[MetricValue] = None
    estimated_rewatch_rate: Optional[MetricValue] = None
    likes: Optional[MetricValue] = None
    comments: Optional[MetricValue] = None
    shares: Optional[MetricValue] = None
    subscribers_gained: Optional[MetricValue] = None

    traffic_sources: Optional[dict[str, float]] = None
    captured_at: datetime = field(default_factory=now_utc)
    schema_version: int = PERFORMANCE_SNAPSHOT_SCHEMA_VERSION

    def __post_init__(self) -> None:
        _require_state_pair(self.views, self.views_state, "views")
        _require_state_pair(self.shown_in_feed, self.shown_in_feed_state, "shown_in_feed")
        _require_state_pair(self.viewed_vs_swiped, self.viewed_vs_swiped_state, "viewed_vs_swiped")
        # MetricValue fields self-validate in their own __post_init__ at
        # construction time — nothing further to check here.

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# EXPERIMENT_RECORD
# ---------------------------------------------------------------------------

ExperimentResult = Literal[
    "pending", "promote", "continue_testing", "revise", "cool_down", "retire",
]


@dataclass
class ExperimentRecord:
    channel: str
    hypothesis: str
    control_format: str
    treatment_format: str
    changed_variable: str
    success_metrics: list[str]
    minimum_sample: int
    start_date: datetime = field(default_factory=now_utc)
    experiment_id: str = field(default_factory=lambda: new_id("exp"))
    end_date: Optional[datetime] = None
    result: Optional[ExperimentResult] = "pending"
    confidence: Optional[float] = None
    decision: Optional[str] = None
    schema_version: int = EXPERIMENT_RECORD_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if len(self.changed_variable.split(",")) > 1:
            raise SchemaError(
                "changed_variable must name exactly one variable — "
                "multi-variable experiments can't attribute results. "
                f"got: {self.changed_variable!r}"
            )

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# UPLOAD_INTENT — added in the hardening pass for the idempotent-upload
# system (docs/v2/ARCHITECTURE_REVIEW.md finding #8: no idempotency concept
# existed anywhere). See youtube/v2/idempotency.py for the reconciliation
# logic that reads/writes these records.
# ---------------------------------------------------------------------------

UPLOAD_INTENT_SCHEMA_VERSION = 1

UploadIntentStatus = Literal["in_progress", "succeeded", "failed"]


@dataclass
class UploadIntent:
    video_id: str
    idempotency_key: str
    channel: str
    upload_intent_id: str = field(default_factory=lambda: new_id("upi"))
    status: UploadIntentStatus = "in_progress"
    attempt_count: int = 1
    youtube_video_id: Optional[str] = None
    last_error: Optional[str] = None
    started_at: datetime = field(default_factory=now_utc)
    updated_at: datetime = field(default_factory=now_utc)
    schema_version: int = UPLOAD_INTENT_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# Schema migrations — lets old persisted records evolve forward instead of
# breaking deserialization when a record type's shape changes.
# ---------------------------------------------------------------------------

def _migrate_video_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """v1 VideoRecords had no lineage fields — backfill with None/generated defaults."""
    data = dict(data)
    data.setdefault("pipeline_run_id", None)
    data.setdefault("experiment_id", None)
    data.setdefault("revision_id", None)
    data.setdefault("parent_video_id", None)
    data.setdefault("generation_id", new_id("gen"))
    data.setdefault("upload_attempt_id", None)
    data.setdefault("content_fingerprint", None)
    data.setdefault("idempotency_key", None)
    data["schema_version"] = 2
    return data


def _migrate_asset_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """v1 AssetRecords had no lineage fields — backfill, inferring what we can from use_count."""
    data = dict(data)
    data.setdefault("license_status", "unknown")
    data.setdefault("commercial_rights", False)
    data.setdefault("verification_timestamp", None)
    data.setdefault("provider_metadata", {})
    data.setdefault("videos_used_in", [])
    data.setdefault("cooldown_history", [])
    data["schema_version"] = 2
    return data


def _migrate_asset_v2_to_v3(data: dict[str, Any]) -> dict[str, Any]:
    """
    v2 AssetRecords predate the footage-approval pool fields. A v2 record
    reaching this migration was, by definition, written before roles/
    approval_status existed — treat it as machine_approved with no role
    restriction (matches how asset_qualification.py's own APPROVED path
    behaved pre-migration: eligible for reuse, not yet role-tagged) rather
    than assuming approval, which would silently promote an unreviewed
    record.
    """
    data = dict(data)
    data.setdefault("roles", [])
    data.setdefault("approval_status", "machine_approved")
    data.setdefault("rejection_reason", None)
    data.setdefault("excluded_topic_ids", [])
    data.setdefault("excluded_topic_clusters", [])
    data.setdefault("visual_density_class", None)
    data.setdefault("motion_class", None)
    data.setdefault("crop_suitability", None)
    data.setdefault("media_variant_id", None)
    data["schema_version"] = 3
    return data


def _migrate_snapshot_v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """
    v1 PerformanceSnapshots had 8 bare-number fields with no state tracking.
    Migrating them to MetricValue: a present numeric value becomes a LIVE
    MetricValue (it was presumably real data, just untracked); a missing
    value becomes None (unchanged meaning: "not attempted").
    """
    data = dict(data)
    bare_metric_fields = [
        "average_view_duration", "average_percentage_viewed", "completion_rate",
        "estimated_rewatch_rate", "likes", "comments", "shares", "subscribers_gained",
    ]
    for field_name in bare_metric_fields:
        raw = data.get(field_name)
        if raw is None:
            data[field_name] = None
        elif isinstance(raw, dict):
            pass  # already migrated/already a MetricValue-shaped dict
        else:
            data[field_name] = {
                "value": raw, "state": DataState.LIVE.value,
                "measured_at": data.get("captured_at", now_utc().isoformat()),
                "source": data.get("source"), "confidence": None,
            }
    data["schema_version"] = 2
    return data


# record_type_name -> {target_version: migration_fn(data_at_target_version_minus_1) -> data_at_target_version}
MIGRATIONS: dict[str, dict[int, Callable[[dict[str, Any]], dict[str, Any]]]] = {
    "VideoRecord": {2: _migrate_video_v1_to_v2},
    "AssetRecord": {2: _migrate_asset_v1_to_v2, 3: _migrate_asset_v2_to_v3},
    "PerformanceSnapshot": {2: _migrate_snapshot_v1_to_v2},
}

CURRENT_VERSIONS: dict[str, int] = {
    "VideoRecord": VIDEO_RECORD_SCHEMA_VERSION,
    "SceneRecord": SCENE_RECORD_SCHEMA_VERSION,
    "AssetRecord": ASSET_RECORD_SCHEMA_VERSION,
    "PerformanceSnapshot": PERFORMANCE_SNAPSHOT_SCHEMA_VERSION,
    "ExperimentRecord": EXPERIMENT_RECORD_SCHEMA_VERSION,
    "UploadIntent": UPLOAD_INTENT_SCHEMA_VERSION,
}


def migrate_record(record_type: str, data: dict[str, Any], target_version: Optional[int] = None) -> dict[str, Any]:
    """
    Upgrades a persisted record's dict representation from whatever version
    it was stored at up to target_version (defaults to that type's current
    version). Raises SchemaError if a migration step is missing — silently
    returning unmigrated data would reintroduce exactly the "unlabeled
    unknown" problem this schema exists to prevent.
    """
    if record_type not in CURRENT_VERSIONS:
        raise SchemaError(f"Unknown record_type={record_type!r} — not in schema.CURRENT_VERSIONS")

    target = target_version if target_version is not None else CURRENT_VERSIONS[record_type]
    current = data.get("schema_version", 1)

    while current < target:
        next_version = current + 1
        migration_fn = MIGRATIONS.get(record_type, {}).get(next_version)
        if migration_fn is None:
            raise SchemaError(
                f"No migration registered for {record_type} v{current} -> v{next_version}. "
                f"Register one in schema.MIGRATIONS before persisting v{next_version} records."
            )
        data = migration_fn(data)
        current = next_version

    return data


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def _serialize(d: dict[str, Any]) -> dict[str, Any]:
    """Recursively convert datetimes and Enums to JSON-safe values."""
    out: dict[str, Any] = {}
    for k, v in d.items():
        out[k] = _serialize_value(v)
    return out


def _serialize_value(v: Any) -> Any:
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, Enum):
        return v.value
    if isinstance(v, dict):
        return {k: _serialize_value(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_serialize_value(x) for x in v]
    return v
