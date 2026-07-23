"""
youtube/v2/idempotency.py
Idempotent upload system — prevents duplicate uploads, partial-upload
confusion, retry duplication, and crash-recovery ambiguity.

Direct fix for ARCHITECTURE_REVIEW.md finding #8: no idempotency concept
existed anywhere in the pipeline before this. `upload_youtube.py` itself is
deliberately not modified in this PR (see docs/v2/PRODUCTION_READINESS_CHECKLIST.md)
— this module defines the reconciliation logic a future integration would
call immediately before and after the actual upload API call.

Design:
  1. Before uploading, compute a content_fingerprint (hash of script +
     scene plan) and an idempotency_key (channel + fingerprint + a
     generation attempt marker).
  2. Check for an existing UploadIntent with that key via
     should_attempt_upload(). Three outcomes:
       - No prior intent, or a stale/failed one -> safe to attempt.
       - A SUCCEEDED intent already exists -> skip entirely, return the
         already-uploaded youtube_video_id (this is the actual duplicate-
         upload prevention).
       - An IN_PROGRESS intent that's still fresh (within
         IN_PROGRESS_TIMEOUT) -> hold; a concurrent/very-recent attempt
         may still be running.
  3. begin_upload_attempt() persists an in_progress UploadIntent BEFORE
     the real upload call — so if the process crashes mid-upload, the
     next run sees "in_progress" (not silence) and can reconcile.
  4. complete_upload_attempt() marks it succeeded (with the real
     youtube_video_id) or failed (with the error) after the call returns.

See docs/v2/COST_MODEL.md's reliability-patterns section and
docs/v2/ARCHITECTURE_REVIEW.md finding #8.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from v2.schema import UploadIntent, now_utc
from v2.storage import StorageAdapter

# How long an "in_progress" intent is trusted to still be genuinely
# running before a new attempt is allowed to proceed anyway (crash
# recovery). Chosen to comfortably exceed a single video's generation +
# upload time under normal conditions.
IN_PROGRESS_TIMEOUT = timedelta(minutes=30)


def compute_content_fingerprint(script_text: str, scene_summary: str) -> str:
    """
    SHA-256 of the actual generated content (script + a stable summary of
    the scene plan — e.g. "|".join(f"{s.media_type}:{s.visual_subject}"
    for s in scenes)). Two generation attempts that produced byte-identical
    content get the same fingerprint even if everything else about the
    attempt (timestamp, generation_id) differs.
    """
    combined = f"{script_text}\n---\n{scene_summary}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def compute_idempotency_key(channel: str, video_id: str, content_fingerprint: str) -> str:
    """
    Scoped to a specific VideoRecord.video_id, not just content — two
    genuinely different videos that happen to produce identical scripts
    (unlikely but not impossible) should not collide, but re-attempting
    the SAME video_id (e.g. a GitHub Actions retry after a crash) must
    produce the SAME key every time, which is exactly what makes this
    idempotent.
    """
    raw = f"{channel}:{video_id}:{content_fingerprint}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


UploadDecision = Literal["proceed", "skip_already_succeeded", "hold_in_progress"]


@dataclass
class ReconciliationResult:
    decision: UploadDecision
    reason: str
    existing_intent: Optional[UploadIntent] = None


def should_attempt_upload(storage: StorageAdapter, idempotency_key: str, now: Optional[datetime] = None) -> ReconciliationResult:
    """
    The core safe-retry check, called BEFORE any upload attempt.
    """
    now = now or now_utc()
    existing = storage.get_upload_intent_by_key(idempotency_key)

    if existing is None:
        return ReconciliationResult(decision="proceed", reason="No prior upload intent for this key.")

    if existing.status == "succeeded":
        return ReconciliationResult(
            decision="skip_already_succeeded",
            reason=(
                f"An upload for this exact content already succeeded "
                f"(youtube_video_id={existing.youtube_video_id}, attempt #{existing.attempt_count}) "
                f"— skipping to prevent a duplicate upload."
            ),
            existing_intent=existing,
        )

    if existing.status == "in_progress":
        started_at = existing.started_at
        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=timezone.utc)
        age = now - started_at
        if age < IN_PROGRESS_TIMEOUT:
            return ReconciliationResult(
                decision="hold_in_progress",
                reason=(
                    f"An upload attempt for this content started {age.total_seconds():.0f}s ago and "
                    f"hasn't resolved yet (timeout is {IN_PROGRESS_TIMEOUT.total_seconds():.0f}s) "
                    f"— holding rather than risking a concurrent duplicate upload."
                ),
                existing_intent=existing,
            )
        return ReconciliationResult(
            decision="proceed",
            reason=(
                f"A prior in_progress attempt started {age.total_seconds():.0f}s ago has exceeded the "
                f"timeout — treating as crashed and allowing a fresh attempt."
            ),
            existing_intent=existing,
        )

    # status == "failed"
    return ReconciliationResult(
        decision="proceed",
        reason=f"Prior attempt #{existing.attempt_count} failed ({existing.last_error!r}) — retrying.",
        existing_intent=existing,
    )


def begin_upload_attempt(
    storage: StorageAdapter,
    video_id: str,
    idempotency_key: str,
    channel: str,
    prior_intent: Optional[UploadIntent] = None,
) -> UploadIntent:
    """
    Persists an in_progress UploadIntent BEFORE the real upload call, so a
    mid-upload crash leaves a visible "in_progress" record instead of
    silence — this is what makes crash recovery possible at all.
    """
    attempt_count = (prior_intent.attempt_count + 1) if prior_intent else 1
    intent = UploadIntent(
        video_id=video_id, idempotency_key=idempotency_key, channel=channel,
        status="in_progress", attempt_count=attempt_count,
    )
    storage.put_upload_intent(intent)
    return intent


def complete_upload_attempt(
    storage: StorageAdapter,
    intent: UploadIntent,
    succeeded: bool,
    youtube_video_id: Optional[str] = None,
    error: Optional[str] = None,
) -> UploadIntent:
    """Finalizes an intent after the real upload call returns (success or failure)."""
    intent.status = "succeeded" if succeeded else "failed"
    intent.youtube_video_id = youtube_video_id
    intent.last_error = error
    intent.updated_at = now_utc()
    storage.put_upload_intent(intent)
    return intent
