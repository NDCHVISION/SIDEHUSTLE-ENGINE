"""
youtube/v2/asset_qualification.py
Pre-render footage qualification — NDCH Finance stop-paid-render-retry-loop
mission (2026-07-26).

Root cause this module fixes: youtube/fetch_footage.py's
search_footage_with_provenance() only ever filtered candidates by their
SEARCH METADATA (query text, provider tags, page URL slug) via
_candidate_is_excluded()/_candidate_needs_review() — never by actually
looking at the downloaded clip's pixels. The real pixel-level check
(youtube/v2/visual_text_screening.py's estimate_text_presence_in_video)
only ever ran AFTER a full paid render (script + premium voice + footage
+ composite), inside generate_live_video()'s Quality Gate step. That
ordering meant a clip with real, visible, readable text (a "calendar
pages turning" clip with baked-in multi-language day labels, confirmed
via real GitHub Actions dispatches on 2026-07-25/26) could be selected,
downloaded, and paid-rendered around multiple times before ever being
rejected — and nothing prevented the exact same clip from being
selected again on the next attempt.

This module adds a THIRD stage between "candidate downloaded" and
"candidate accepted for compositing": qualify_candidate() screens the
already-downloaded clip's own pixels (reusing the existing, real
edge-density heuristic — no new detection algorithm) and classifies it
into one of three states:

- APPROVED: no meaningful evidence of on-screen text. Safe for
  unattended rendering.
- REJECTED: strong evidence of on-screen text/branding. Never
  eligible for unattended rendering again — persisted to a durable,
  cross-run denylist keyed by the provider's own stable asset ID (not
  a local temp path, which changes every download).
- REVIEW_REQUIRED: moderate/ambiguous evidence (the same real,
  documented tradeoff as visual_text_screening.py's clock-face
  case — a geometric pattern or repeating structure that this
  lightweight, non-OCR heuristic cannot reliably distinguish from
  text without full computer vision). Not treated as approved, not
  treated as rejected — excluded from unattended rendering until a
  human clears it, but not permanently denylisted since it may be
  genuinely fine footage.

Registries are plain JSON, keyed by "{provider}:{asset_id}", and
deliberately store no local file paths (per this mission's explicit
constraint) — only provider-stable identifiers and reasons.

Production-throughput fix (2026-08-07): the JSON registries above only
ever existed on the ephemeral GitHub Actions runner disk — nothing
persisted an APPROVED verdict across separate workflow runs, so every
render re-earned "clean footage" from scratch. `qualify_candidate()` now
optionally writes through to youtube/v2/storage.py's already-provisioned,
Redis-backed AssetRecord store (the same store VideoRecord/SceneRecord
already use) when a caller passes a `storage`/`channel`, and
`select_from_approved_pool()` reads that same durable store to let
production draw from previously-qualified assets before ever hitting a
live Pexels/Pixabay search. The local JSON registries are unchanged and
remain the human-reviewed canonical seed/denylist layer — this is
additive, not a replacement.
"""

from __future__ import annotations

import json
import random as _random
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from v2.schema import AssetRecord
    from v2.storage import StorageAdapter

REJECTED_ASSETS_PATH = Path(__file__).parent / "config" / "rejected_visual_assets.json"
APPROVED_ASSETS_PATH = Path(__file__).parent / "config" / "approved_visual_assets.json"

STATUS_APPROVED = "APPROVED"
STATUS_REJECTED = "REJECTED"
STATUS_REVIEW_REQUIRED = "REVIEW_REQUIRED"

# Pexels/Pixabay page URLs both end in "-<stable-numeric-id>/" (e.g.
# ".../flipping-calendar-pages-in-motion-35332817/") — this is the
# provider's own durable identifier for the asset, independent of which
# specific resolution/file variant get downloaded (download_url embeds a
# separate, file-specific ID that isn't a stable per-clip identifier).
_STABLE_ID_RE = re.compile(r"-(\d+)/?$")


def extract_stable_asset_id(page_url: str) -> Optional[str]:
    """Real provider asset ID parsed from the page URL — None (never a
    guessed/fabricated ID) if the URL doesn't match the expected shape."""
    if not page_url:
        return None
    match = _STABLE_ID_RE.search(page_url.rstrip("/") + "/")
    return match.group(1) if match else None


def registry_key(provider: str, asset_id: str) -> str:
    return f"{provider}:{asset_id}"


@dataclass
class AssetQualificationRecord:
    provider: str
    provider_asset_id: str
    source_url: str
    status: str  # APPROVED | REJECTED | REVIEW_REQUIRED
    reason: str
    detecting_rule: str
    reviewed_frame_checksum: Optional[str]
    timestamp: str
    rejection_scope: str  # "permanent" | "cooldown" | "n/a" (approved/review)


def load_registry(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def save_registry(path: Path, registry: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, sort_keys=True), encoding="utf-8")


def is_denylisted(provider: str, asset_id: str, rejected_registry: dict) -> bool:
    """True only for a PERMANENT rejection — a cooldown-scoped rejection
    is not a permanent denylist entry (not used by this mission's
    confirmed-real-violation entries, but the field exists so a future,
    less-severe rejection reason isn't forced to be permanent)."""
    entry = rejected_registry.get(registry_key(provider, asset_id))
    return bool(entry) and entry.get("rejection_scope") == "permanent"


def _sha256_of_file(path: str) -> Optional[str]:
    import hashlib

    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except Exception:  # noqa: BLE001
        return None


def classify_local_clip(local_path: str) -> tuple[str, float, str]:
    """
    Screens an already-downloaded clip's own pixels — reuses
    visual_text_screening.py's real edge-density heuristic (the exact
    detector generate_live_video()'s Quality Gate step already uses
    post-render), just run earlier, before any compositing or paid
    provider call. Returns (status, confidence, detecting_rule).
    """
    from v2.visual_text_screening import DEFAULT_REJECT_THRESHOLD, DEFAULT_REVIEW_THRESHOLD, estimate_text_presence_in_video

    duration = None
    try:
        import subprocess

        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", local_path],
            capture_output=True, text=True, timeout=30,
        )
        duration = float(json.loads(probe.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        pass

    if not duration:
        # Can't probe the file at all — nothing to screen. Treated as
        # REVIEW_REQUIRED (not silently approved), matching this
        # module's own "never fabricate an APPROVED for unmeasured
        # content" contract.
        return STATUS_REVIEW_REQUIRED, 0.0, "unprobeable_file"

    sample_times = [duration * f for f in (0.15, 0.5, 0.85)]
    estimate = estimate_text_presence_in_video(local_path, sample_times)

    if estimate.confidence >= DEFAULT_REJECT_THRESHOLD:
        return STATUS_REJECTED, estimate.confidence, estimate.method
    if estimate.confidence >= DEFAULT_REVIEW_THRESHOLD:
        return STATUS_REVIEW_REQUIRED, estimate.confidence, estimate.method
    return STATUS_APPROVED, estimate.confidence, estimate.method


def qualify_candidate(
    provider: str,
    page_url: str,
    source_url: str,
    local_path: str,
    rejected_registry: Optional[dict] = None,
    approved_registry: Optional[dict] = None,
    storage: Optional["StorageAdapter"] = None,
    channel: Optional[str] = None,
    role: Optional[str] = None,
    topic_id: Optional[str] = None,
) -> AssetQualificationRecord:
    """
    Main entry point. Checks the durable denylist FIRST (no re-download,
    no re-screening needed for an asset already confirmed bad) — the
    direct fix for the confirmed real defect (the same calendar clip,
    Pexels asset 35332817, being reselected and re-rendered on multiple
    separate paid attempts). Only screens pixels for assets not already
    known-bad.

    `storage`/`channel`/`role`/`topic_id` are additive and optional —
    every existing caller/test that omits them gets byte-for-byte the
    same behavior as before. When a caller passes `storage` and
    `channel` (the real Finance pipeline call site does), an
    APPROVED/REVIEW_REQUIRED verdict is also written through to the
    durable Redis-backed AssetRecord pool (see module docstring) so it
    survives past this GitHub Actions job, in addition to the existing
    local-JSON registry write.
    """
    rejected_registry = rejected_registry if rejected_registry is not None else load_registry(REJECTED_ASSETS_PATH)
    approved_registry = approved_registry if approved_registry is not None else load_registry(APPROVED_ASSETS_PATH)

    asset_id = extract_stable_asset_id(page_url) or f"unknown_{provider}_{Path(local_path).stem}"
    key = registry_key(provider, asset_id)
    now = datetime.now(timezone.utc).isoformat()

    if is_denylisted(provider, asset_id, rejected_registry):
        existing = rejected_registry[key]
        return AssetQualificationRecord(
            provider=provider, provider_asset_id=asset_id, source_url=source_url,
            status=STATUS_REJECTED, reason=f"previously denylisted: {existing.get('reason', '')}",
            detecting_rule=existing.get("detecting_rule", "prior_rejection"),
            reviewed_frame_checksum=existing.get("reviewed_frame_checksum"),
            timestamp=now, rejection_scope="permanent",
        )

    status, confidence, detecting_rule = classify_local_clip(local_path)
    checksum = _sha256_of_file(local_path)
    reason = f"edge-density confidence {confidence:.3f}"

    record = AssetQualificationRecord(
        provider=provider, provider_asset_id=asset_id, source_url=source_url,
        status=status, reason=reason, detecting_rule=detecting_rule,
        reviewed_frame_checksum=checksum, timestamp=now,
        rejection_scope="permanent" if status == STATUS_REJECTED else "n/a",
    )

    if status == STATUS_REJECTED:
        rejected_registry[key] = asdict(record)
        save_registry(REJECTED_ASSETS_PATH, rejected_registry)
    elif status == STATUS_APPROVED:
        approved_registry[key] = asdict(record)
        save_registry(APPROVED_ASSETS_PATH, approved_registry)
    # REVIEW_REQUIRED is intentionally not persisted to either registry —
    # it is neither a durable approval nor a durable denial (see module
    # docstring); a human decision is what actually resolves it.

    if storage is not None and channel is not None and status in (STATUS_APPROVED, STATUS_REVIEW_REQUIRED):
        _persist_to_asset_pool(storage, record, channel=channel, role=role, topic_id=topic_id)

    return record


def _persist_to_asset_pool(
    storage: "StorageAdapter",
    record: AssetQualificationRecord,
    channel: str,
    role: Optional[str],
    topic_id: Optional[str],
) -> None:
    """
    Writes/updates the durable AssetRecord for this asset so the next
    render (a separate GitHub Actions job, on a fresh runner) can find it
    via select_from_approved_pool() instead of re-earning approval from a
    fresh live search. Non-fatal on failure — a render must not fail just
    because the durability write failed; it only means this asset won't
    be pool-eligible next time either, same as before this change existed.
    """
    from v2.schema import AssetRecord, now_utc
    from v2.storage import StorageError

    key = registry_key(record.provider, record.provider_asset_id)
    new_status = "review_required" if record.status == STATUS_REVIEW_REQUIRED else "machine_approved"

    try:
        existing = storage.get_asset(key)
    except StorageError as exc:
        print(f"[asset_qualification] degraded: could not read asset pool for {key}: {exc}")
        return

    try:
        if existing is not None:
            # Law: human approval/rejection outranks a later automatic
            # (re-)qualification — never let an automatic pass downgrade
            # a human decision.
            if existing.approval_status in ("human_approved", "human_rejected"):
                storage.put_asset(existing)
                return
            if role and role not in existing.roles:
                existing.roles.append(role)
            existing.approval_status = new_status
            existing.verification_timestamp = now_utc()
            storage.put_asset(existing)
            return

        asset = AssetRecord(
            source_provider=record.provider,  # type: ignore[arg-type]
            local_path_or_storage_key=record.source_url,
            file_hash=record.reviewed_frame_checksum or "",
            channel=channel,
            visual_archetype=role or "",
            asset_id=key,
            source_url=record.source_url,
            provider_asset_id=record.provider_asset_id,
            roles=[role] if role else [],
            approval_status=new_status,
        )
        storage.put_asset(asset)
    except StorageError as exc:
        print(f"[asset_qualification] degraded: could not persist asset pool entry for {key}: {exc}")


def select_from_approved_pool(
    storage: "StorageAdapter",
    channel: str,
    role: str,
    topic_id: Optional[str] = None,
    topic_cluster: Optional[str] = None,
    exclusions: Optional[list[str]] = None,
) -> Optional["AssetRecord"]:
    """
    Looks up durably-qualified assets for `channel` and filters to ones
    eligible right now for `role` — human_rejected, review_required,
    cooldown-active, and topic/topic-cluster-excluded assets are never
    returned. Returns the best-scoring eligible candidate, or None if the
    pool has nothing eligible (the caller falls through to a live search
    in that case — this function never itself searches a provider).

    Selection is weighted, not `random.choice()` over everything: a
    human_approved record scores above a machine_approved one, and
    novelty (fewer prior uses, longer since last use) is favored over
    always returning the single most-used asset for a role. A small
    amount of randomness applies only among candidates that end up
    near-tied at the top, so repeated calls for the same role don't
    always return the exact same asset.
    """
    from v2.schema import now_utc

    exclusions = exclusions or []
    candidates = storage.find_assets_by_channel(channel)

    # LocalFileStorageAdapter's find_assets_by_channel is append-only and
    # does not dedupe to the latest write per asset_id (unlike its own
    # query_videos, and unlike RedisStorageAdapter's set-backed version,
    # which is naturally deduped) — an asset updated by
    # _persist_to_asset_pool()'s reuse-tracking writes would otherwise
    # show up here multiple times, stale entries included. Dedupe
    # defensively here so this function behaves identically on both
    # backends rather than depending on that adapter-specific detail.
    latest_by_id: dict[str, "AssetRecord"] = {}
    for asset in candidates:
        latest_by_id[asset.asset_id] = asset
    candidates = list(latest_by_id.values())

    eligible = []
    for asset in candidates:
        if asset.asset_id in exclusions:
            continue
        if role not in asset.roles:
            continue
        if asset.approval_status not in ("machine_approved", "human_approved"):
            continue
        if asset.cooldown_until is not None and asset.cooldown_until > now_utc():
            continue
        if topic_id and topic_id in asset.excluded_topic_ids:
            continue
        if topic_cluster and topic_cluster in asset.excluded_topic_clusters:
            continue
        eligible.append(asset)

    if not eligible:
        return None

    def _score(asset) -> float:
        score = 5.0 if asset.approval_status == "human_approved" else 0.0
        score -= min(asset.use_count, 10) * 0.5
        if asset.last_used_at is not None:
            days_since = (now_utc() - asset.last_used_at).total_seconds() / 86400.0
            score += min(max(days_since, 0.0), 30.0) * 0.05
        return score

    scored = sorted(eligible, key=_score, reverse=True)
    top_score = _score(scored[0])
    top_tier = [a for a in scored if abs(_score(a) - top_score) < 0.25]
    return _random.choice(top_tier)
