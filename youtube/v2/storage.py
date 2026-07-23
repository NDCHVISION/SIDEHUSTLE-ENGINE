"""
youtube/v2/storage.py
Storage adapter for NDCH Media Engine V2 records.

Two backends:
  - RedisStorageAdapter  — Upstash Redis (already provisioned; same instance the
                            Vercel dashboard reads via web/lib/pipeline/kv.ts).
                            Selected by STORAGE_BACKEND=redis (default).
  - LocalFileStorageAdapter — newline-delimited JSON on local disk. Used by tests
                            and DRY_RUN mode so nothing requires live Redis
                            credentials to validate pipeline logic.
                            Selected by STORAGE_BACKEND=local.

Swapping to a different backing store later (e.g. Postgres) means writing one
new class against StorageAdapter and changing STORAGE_BACKEND — nothing else
in the pipeline should need to change. See docs/v2/DATA_MODEL.md.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional, Protocol

from .schema import (
    AssetRecord,
    ExperimentRecord,
    PerformanceSnapshot,
    SceneRecord,
    UploadIntent,
    VideoRecord,
    now_utc,
)

KEY_PREFIX = "v2"


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

class StorageAdapter(Protocol):
    def put_video(self, record: VideoRecord) -> None: ...
    def get_video(self, video_id: str) -> Optional[VideoRecord]: ...
    def query_videos(self, channel: str, **filters: Any) -> list[VideoRecord]: ...

    def put_scene(self, record: SceneRecord) -> None: ...
    def get_scenes_for_video(self, video_id: str) -> list[SceneRecord]: ...

    def put_asset(self, record: AssetRecord) -> None: ...
    def get_asset(self, asset_id: str) -> Optional[AssetRecord]: ...
    def find_assets_by_hash(self, file_hash: str) -> list[AssetRecord]: ...
    def find_assets_by_channel(self, channel: str) -> list[AssetRecord]: ...

    def put_performance_snapshot(self, record: PerformanceSnapshot) -> None: ...
    def get_performance_history(self, video_id: str) -> list[PerformanceSnapshot]: ...

    def put_experiment(self, record: ExperimentRecord) -> None: ...
    def get_experiments(self, channel: str) -> list[ExperimentRecord]: ...

    def get_recent_topics(self, channel: str, cluster: str, within_days: int) -> list[str]: ...
    def get_recent_hooks(self, channel: str, within_days: int) -> list[str]: ...

    # Added in the hardening pass — see youtube/v2/idempotency.py.
    def put_upload_intent(self, record: "UploadIntent") -> None: ...
    def get_upload_intent_by_key(self, idempotency_key: str) -> Optional["UploadIntent"]: ...


class StorageError(RuntimeError):
    """Raised when a storage backend fails in a way the caller must not swallow silently."""


# ---------------------------------------------------------------------------
# Local file backend (tests, DRY_RUN — no live credentials required)
# ---------------------------------------------------------------------------

class LocalFileStorageAdapter:
    """
    Append-only NDJSON files under a local directory, one file per record type.
    Deliberately simple: this backend exists to make pipeline logic testable
    and to power DRY_RUN mode, not to be a production store.
    """

    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, kind: str) -> Path:
        return self.base_dir / f"{kind}.ndjson"

    def _append(self, kind: str, record_dict: dict[str, Any]) -> None:
        with self._path(kind).open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record_dict) + "\n")

    def _read_all(self, kind: str) -> list[dict[str, Any]]:
        p = self._path(kind)
        if not p.exists():
            return []
        rows = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def put_video(self, record: VideoRecord) -> None:
        self._append("videos", record.to_dict())

    def get_video(self, video_id: str) -> Optional[VideoRecord]:
        matches = [r for r in self._read_all("videos") if r["video_id"] == video_id]
        return _dict_to_video(matches[-1]) if matches else None

    def query_videos(self, channel: str, **filters: Any) -> list[VideoRecord]:
        rows = [r for r in self._read_all("videos") if r["channel"] == channel]
        # de-duplicate to latest version per video_id (append-only log semantics)
        latest: dict[str, dict[str, Any]] = {}
        for r in rows:
            latest[r["video_id"]] = r
        results = list(latest.values())
        for key, val in filters.items():
            results = [r for r in results if r.get(key) == val]
        return [_dict_to_video(r) for r in results]

    def put_scene(self, record: SceneRecord) -> None:
        self._append("scenes", record.to_dict())

    def get_scenes_for_video(self, video_id: str) -> list[SceneRecord]:
        rows = [r for r in self._read_all("scenes") if r["video_id"] == video_id]
        return [_dict_to_scene(r) for r in rows]

    def put_asset(self, record: AssetRecord) -> None:
        self._append("assets", record.to_dict())

    def get_asset(self, asset_id: str) -> Optional[AssetRecord]:
        matches = [r for r in self._read_all("assets") if r["asset_id"] == asset_id]
        return _dict_to_asset(matches[-1]) if matches else None

    def find_assets_by_hash(self, file_hash: str) -> list[AssetRecord]:
        rows = [r for r in self._read_all("assets") if r["file_hash"] == file_hash]
        return [_dict_to_asset(r) for r in rows]

    def find_assets_by_channel(self, channel: str) -> list[AssetRecord]:
        rows = [r for r in self._read_all("assets") if r["channel"] == channel]
        return [_dict_to_asset(r) for r in rows]

    def put_performance_snapshot(self, record: PerformanceSnapshot) -> None:
        self._append("performance", record.to_dict())

    def get_performance_history(self, video_id: str) -> list[PerformanceSnapshot]:
        rows = [r for r in self._read_all("performance") if r["video_id"] == video_id]
        return [_dict_to_snapshot(r) for r in rows]

    def put_experiment(self, record: ExperimentRecord) -> None:
        self._append("experiments", record.to_dict())

    def get_experiments(self, channel: str) -> list[ExperimentRecord]:
        rows = [r for r in self._read_all("experiments") if r["channel"] == channel]
        return [_dict_to_experiment(r) for r in rows]

    def get_recent_topics(self, channel: str, cluster: str, within_days: int) -> list[str]:
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
        rows = self.query_videos(channel=channel, topic_cluster=cluster)
        return [
            v.topic_id for v in rows
            if v.created_at.replace(tzinfo=timezone.utc) >= cutoff
        ]

    def get_recent_hooks(self, channel: str, within_days: int) -> list[str]:
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
        rows = self.query_videos(channel=channel)
        return [
            v.hook_id for v in rows
            if v.created_at.replace(tzinfo=timezone.utc) >= cutoff
        ]

    def put_upload_intent(self, record: UploadIntent) -> None:
        self._append("upload_intents", record.to_dict())

    def get_upload_intent_by_key(self, idempotency_key: str) -> Optional[UploadIntent]:
        matches = [r for r in self._read_all("upload_intents") if r["idempotency_key"] == idempotency_key]
        return _dict_to_upload_intent(matches[-1]) if matches else None


# ---------------------------------------------------------------------------
# Redis backend (production — Upstash, already provisioned)
# ---------------------------------------------------------------------------

class RedisStorageAdapter:
    """
    Upstash Redis-backed storage. Uses the same UPSTASH_REDIS_REST_URL /
    UPSTASH_REDIS_REST_TOKEN already provisioned for the Vercel dashboard
    (confirmed live in docs/v2/CURRENT_SYSTEM_MAP.md).

    Key layout:
      v2:video:{video_id}                     -> JSON VideoRecord
      v2:videos:by_channel:{channel}          -> set of video_ids
      v2:scene:{scene_id}                     -> JSON SceneRecord
      v2:scenes:by_video:{video_id}           -> set of scene_ids
      v2:asset:{asset_id}                     -> JSON AssetRecord
      v2:assets:by_hash:{file_hash}           -> set of asset_ids
      v2:assets:by_channel:{channel}          -> set of asset_ids
      v2:performance:{video_id}               -> list (Redis list) of JSON snapshots
      v2:experiment:{experiment_id}           -> JSON ExperimentRecord
      v2:experiments:by_channel:{channel}     -> set of experiment_ids
    """

    def __init__(self) -> None:
        url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip()
        token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
        if not url or not token:
            raise StorageError(
                "UPSTASH_REDIS_REST_URL/TOKEN not set — RedisStorageAdapter cannot start. "
                "Use STORAGE_BACKEND=local for testing/dry-run instead of silently "
                "falling back (this is the exact silent-degradation pattern V2 exists to remove)."
            )
        try:
            from upstash_redis import Redis  # type: ignore[import]
        except ImportError as exc:
            raise StorageError(
                "upstash-redis package not installed. Add `upstash-redis` to requirements.txt."
            ) from exc
        self._r = Redis(url=url, token=token)

    def put_video(self, record: VideoRecord) -> None:
        d = record.to_dict()
        self._r.set(f"{KEY_PREFIX}:video:{record.video_id}", json.dumps(d))
        self._r.sadd(f"{KEY_PREFIX}:videos:by_channel:{record.channel}", record.video_id)

    def get_video(self, video_id: str) -> Optional[VideoRecord]:
        raw = self._r.get(f"{KEY_PREFIX}:video:{video_id}")
        return _dict_to_video(json.loads(raw)) if raw else None

    def query_videos(self, channel: str, **filters: Any) -> list[VideoRecord]:
        ids = self._r.smembers(f"{KEY_PREFIX}:videos:by_channel:{channel}") or []
        records = [self.get_video(vid) for vid in ids]
        results = [r for r in records if r is not None]
        for key, val in filters.items():
            results = [r for r in results if getattr(r, key, None) == val]
        return results

    def put_scene(self, record: SceneRecord) -> None:
        self._r.set(f"{KEY_PREFIX}:scene:{record.scene_id}", json.dumps(record.to_dict()))
        self._r.sadd(f"{KEY_PREFIX}:scenes:by_video:{record.video_id}", record.scene_id)

    def get_scenes_for_video(self, video_id: str) -> list[SceneRecord]:
        ids = self._r.smembers(f"{KEY_PREFIX}:scenes:by_video:{video_id}") or []
        out = []
        for sid in ids:
            raw = self._r.get(f"{KEY_PREFIX}:scene:{sid}")
            if raw:
                out.append(_dict_to_scene(json.loads(raw)))
        return out

    def put_asset(self, record: AssetRecord) -> None:
        self._r.set(f"{KEY_PREFIX}:asset:{record.asset_id}", json.dumps(record.to_dict()))
        self._r.sadd(f"{KEY_PREFIX}:assets:by_hash:{record.file_hash}", record.asset_id)
        self._r.sadd(f"{KEY_PREFIX}:assets:by_channel:{record.channel}", record.asset_id)

    def get_asset(self, asset_id: str) -> Optional[AssetRecord]:
        raw = self._r.get(f"{KEY_PREFIX}:asset:{asset_id}")
        return _dict_to_asset(json.loads(raw)) if raw else None

    def find_assets_by_hash(self, file_hash: str) -> list[AssetRecord]:
        ids = self._r.smembers(f"{KEY_PREFIX}:assets:by_hash:{file_hash}") or []
        return [a for a in (self.get_asset(i) for i in ids) if a is not None]

    def find_assets_by_channel(self, channel: str) -> list[AssetRecord]:
        ids = self._r.smembers(f"{KEY_PREFIX}:assets:by_channel:{channel}") or []
        return [a for a in (self.get_asset(i) for i in ids) if a is not None]

    def put_performance_snapshot(self, record: PerformanceSnapshot) -> None:
        self._r.rpush(f"{KEY_PREFIX}:performance:{record.video_id}", json.dumps(record.to_dict()))

    def get_performance_history(self, video_id: str) -> list[PerformanceSnapshot]:
        raw_list = self._r.lrange(f"{KEY_PREFIX}:performance:{video_id}", 0, -1) or []
        return [_dict_to_snapshot(json.loads(r)) for r in raw_list]

    def put_experiment(self, record: ExperimentRecord) -> None:
        self._r.set(f"{KEY_PREFIX}:experiment:{record.experiment_id}", json.dumps(record.to_dict()))
        self._r.sadd(f"{KEY_PREFIX}:experiments:by_channel:{record.channel}", record.experiment_id)

    def get_experiments(self, channel: str) -> list[ExperimentRecord]:
        ids = self._r.smembers(f"{KEY_PREFIX}:experiments:by_channel:{channel}") or []
        out = []
        for eid in ids:
            raw = self._r.get(f"{KEY_PREFIX}:experiment:{eid}")
            if raw:
                out.append(_dict_to_experiment(json.loads(raw)))
        return out

    def get_recent_topics(self, channel: str, cluster: str, within_days: int) -> list[str]:
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
        videos = self.query_videos(channel=channel, topic_cluster=cluster)
        return [v.topic_id for v in videos if v.created_at.replace(tzinfo=timezone.utc) >= cutoff]

    def get_recent_hooks(self, channel: str, within_days: int) -> list[str]:
        from datetime import datetime, timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(days=within_days)
        videos = self.query_videos(channel=channel)
        return [v.hook_id for v in videos if v.created_at.replace(tzinfo=timezone.utc) >= cutoff]

    def put_upload_intent(self, record: UploadIntent) -> None:
        # Keyed by idempotency_key (not upload_intent_id) — that's the
        # actual lookup key reconcile_upload() needs, and SET (not
        # RPUSH) is correct here since each idempotency_key should only
        # ever have one current intent record, overwritten in place as
        # its status advances (in_progress -> succeeded/failed).
        self._r.set(f"{KEY_PREFIX}:upload_intent:{record.idempotency_key}", json.dumps(record.to_dict()))

    def get_upload_intent_by_key(self, idempotency_key: str) -> Optional[UploadIntent]:
        raw = self._r.get(f"{KEY_PREFIX}:upload_intent:{idempotency_key}")
        return _dict_to_upload_intent(json.loads(raw)) if raw else None


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_storage_adapter() -> StorageAdapter:
    """
    Select a storage backend from STORAGE_BACKEND (default: redis).
    Never silently degrades from redis to local — that would be the same
    silent-fallback anti-pattern this system exists to eliminate. If Redis
    is requested and unavailable, this raises rather than falling back.
    """
    backend = os.environ.get("STORAGE_BACKEND", "redis").strip().lower()
    if backend == "local":
        base = os.environ.get("LOCAL_STORAGE_DIR", "temp/v2_storage")
        return LocalFileStorageAdapter(base)
    if backend == "redis":
        return RedisStorageAdapter()
    raise StorageError(f"Unknown STORAGE_BACKEND={backend!r} (expected 'redis' or 'local')")


# ---------------------------------------------------------------------------
# Deserialization helpers
# ---------------------------------------------------------------------------

def _parse_dt(v: Any):
    from datetime import datetime

    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    return datetime.fromisoformat(v)


def _dict_to_video(d: dict[str, Any]) -> VideoRecord:
    from .schema import DataState, migrate_record

    d = migrate_record("VideoRecord", dict(d))
    d["publication_time"] = _parse_dt(d.get("publication_time"))
    d["created_at"] = _parse_dt(d.get("created_at"))
    d["updated_at"] = _parse_dt(d.get("updated_at"))
    d["analytics_status"] = DataState(d.get("analytics_status", DataState.UNAVAILABLE.value))
    return VideoRecord(**d)


def _dict_to_scene(d: dict[str, Any]) -> SceneRecord:
    from .schema import migrate_record

    d = migrate_record("SceneRecord", dict(d))
    return SceneRecord(**d)


def _dict_to_asset(d: dict[str, Any]) -> AssetRecord:
    from .schema import migrate_record

    d = migrate_record("AssetRecord", dict(d))
    d["first_used_at"] = _parse_dt(d.get("first_used_at"))
    d["last_used_at"] = _parse_dt(d.get("last_used_at"))
    d["cooldown_until"] = _parse_dt(d.get("cooldown_until"))
    d["verification_timestamp"] = _parse_dt(d.get("verification_timestamp"))
    return AssetRecord(**d)


def _dict_to_metric_value(raw: Any):
    """Reconstructs a MetricValue from its serialized dict form, or passes through None."""
    from .schema import DataState, MetricValue

    if raw is None:
        return None
    return MetricValue(
        value=raw.get("value"),
        state=DataState(raw["state"]),
        measured_at=_parse_dt(raw.get("measured_at")) or now_utc(),
        source=raw.get("source"),
        confidence=raw.get("confidence"),
    )


def _dict_to_snapshot(d: dict[str, Any]) -> PerformanceSnapshot:
    from .schema import DataState, migrate_record

    d = migrate_record("PerformanceSnapshot", dict(d))
    d["captured_at"] = _parse_dt(d.get("captured_at"))
    d["status"] = DataState(d["status"])
    d["views_state"] = DataState(d.get("views_state", DataState.UNAVAILABLE.value))
    d["shown_in_feed_state"] = DataState(d.get("shown_in_feed_state", DataState.UNAVAILABLE.value))
    d["viewed_vs_swiped_state"] = DataState(d.get("viewed_vs_swiped_state", DataState.UNAVAILABLE.value))
    for metric_field in (
        "average_view_duration", "average_percentage_viewed", "completion_rate",
        "estimated_rewatch_rate", "likes", "comments", "shares", "subscribers_gained",
    ):
        d[metric_field] = _dict_to_metric_value(d.get(metric_field))
    return PerformanceSnapshot(**d)


def _dict_to_experiment(d: dict[str, Any]) -> ExperimentRecord:
    d = dict(d)
    d["start_date"] = _parse_dt(d.get("start_date"))
    d["end_date"] = _parse_dt(d.get("end_date"))
    return ExperimentRecord(**d)


def _dict_to_upload_intent(d: dict[str, Any]) -> UploadIntent:
    d = dict(d)
    d["started_at"] = _parse_dt(d.get("started_at"))
    d["updated_at"] = _parse_dt(d.get("updated_at"))
    return UploadIntent(**d)
