"""
youtube/v2/schema.py
Durable, versioned record types for the NDCH Media Engine V2.

Design rules (see docs/v2/DATA_MODEL.md):
  - Every measured/estimated numeric field is paired with a DataState.
  - No field defaults to a magic number standing in for "unknown"
    (this is the direct fix for web/lib/pipeline/index.ts:65's `views ?? 200`
    and dashboard/earnings_tracker.py's hardcoded `avg_views_per_video = 200`).
  - Plain stdlib dataclasses — no new required dependency for the schema itself.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal, Optional

SCHEMA_VERSION = 1


# ---------------------------------------------------------------------------
# Data-state truth model — the Phase 1 foundational fix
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
    schema_version: int = SCHEMA_VERSION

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
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


# ---------------------------------------------------------------------------
# ASSET_RECORD
# ---------------------------------------------------------------------------

AssetSource = Literal[
    "pexels", "pixabay", "generated", "screen_recording", "branded_component", "kling",
]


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
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return _serialize(asdict(self))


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
    average_view_duration: Optional[float] = None
    average_percentage_viewed: Optional[float] = None
    completion_rate: Optional[float] = None
    estimated_rewatch_rate: Optional[float] = None
    likes: Optional[int] = None
    comments: Optional[int] = None
    shares: Optional[int] = None
    subscribers_gained: Optional[int] = None
    traffic_sources: Optional[dict[str, float]] = None
    captured_at: datetime = field(default_factory=now_utc)
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        _require_state_pair(self.views, self.views_state, "views")
        _require_state_pair(self.shown_in_feed, self.shown_in_feed_state, "shown_in_feed")
        _require_state_pair(self.viewed_vs_swiped, self.viewed_vs_swiped_state, "viewed_vs_swiped")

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
    schema_version: int = SCHEMA_VERSION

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
