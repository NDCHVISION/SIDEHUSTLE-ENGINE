"""
youtube/v2/canary.py
Phase 11 (docs/v2/LIVE_VALIDATION_AND_CANARY.md): the ONLY code path in
this system that can call the real YouTube upload API from the V2
pipeline. Gated by CANARY_MODE (youtube/v2/flags.py, defaults False).

Every upload this module can perform is:
  - unlisted, never public — youtube/upload_youtube.py's upload_video()
    gained an additive privacy_status parameter for exactly this; this
    module always passes "unlisted". A technical-validation upload
    proves the pipeline can reach YouTube successfully; it says nothing
    about audience response and must never be presented as if it does
    (docs/v2/CANARY_TECHNICAL_VS_AUDIENCE.md).
  - for a single, explicitly human-selected video — never a batch, never
    inferred from a queue.
  - blocked without a recorded human approval (human_approved=True AND a
    non-empty human_approved_by identifying who approved it).
  - idempotent — youtube/v2/idempotency.py's UploadIntent reconciliation
    runs before any real API call, so a retry/crash can never produce a
    duplicate upload.
  - stripped of affiliate/referral content via
    youtube/v2/affiliates.py's strip_affiliate_metadata_for_growth_mode(),
    regardless of the video's own monetization_mode — belt-and-suspenders
    on top of growth_priority already being the pipeline default.
  - followed only by an honest DataState.UNAVAILABLE analytics_status,
    never an assumed number.

upload_youtube.py itself is not otherwise modified — this module calls
it (lazily, mirroring youtube/v2/providers.py's pattern, so this module
imports and unit-tests cleanly without the google-api-python-client
dependency installed) rather than reimplementing any of it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from v2.affiliates import strip_affiliate_metadata_for_growth_mode
from v2.flags import is_enabled
from v2.idempotency import (
    begin_upload_attempt,
    complete_upload_attempt,
    compute_content_fingerprint,
    compute_idempotency_key,
    should_attempt_upload,
)
from v2.schema import DataState, VideoRecord
from v2.storage import StorageAdapter

CanaryDecision = str  # "uploaded" | "skipped_already_succeeded" | "held_in_progress" | "blocked"


@dataclass
class CanaryUploadRequest:
    video: VideoRecord
    video_path: str
    description: str
    tags: list[str]
    script_text: str
    scene_summary: str
    human_approved: bool = False
    human_approved_by: str = ""


@dataclass
class CanaryUploadResult:
    decision: CanaryDecision
    youtube_video_id: Optional[str]
    reason: str


def run_canary_upload(
    storage: StorageAdapter,
    request: CanaryUploadRequest,
    upload_fn: Optional[Callable[..., str]] = None,
) -> CanaryUploadResult:
    """
    The single entry point for a real (but unlisted, technical-validation
    only) YouTube upload. Every gate below is checked, in order, before
    any real API call happens — `upload_fn` is only ever invoked after
    CANARY_MODE, human approval, and idempotency have all cleared.
    """
    if not is_enabled("CANARY_MODE"):
        return CanaryUploadResult(
            decision="blocked", youtube_video_id=None,
            reason="CANARY_MODE is not enabled — refusing to upload.",
        )

    if not request.human_approved or not request.human_approved_by.strip():
        return CanaryUploadResult(
            decision="blocked", youtube_video_id=None,
            reason="Human approval is required and was not recorded (human_approved=True "
                   "with a non-empty human_approved_by) — refusing to upload.",
        )

    if upload_fn is None:
        import upload_youtube as _upload_youtube_module  # lazy: keeps this module importable/testable without google-api-python-client
        upload_fn = _upload_youtube_module.upload_video

    # Strip affiliate/referral content regardless of the video's own
    # monetization_mode — this upload proves technical reachability, not
    # a monetization experiment, and must never carry a referral link.
    stripped = strip_affiliate_metadata_for_growth_mode({
        "title": request.video.title,
        "description": request.description,
        "script": request.script_text,
        "tags": list(request.tags),
        "cta_type": request.video.cta_type,
    })

    fingerprint = compute_content_fingerprint(request.script_text, request.scene_summary)
    idempotency_key = compute_idempotency_key(request.video.channel, request.video.video_id, fingerprint)

    reconciliation = should_attempt_upload(storage, idempotency_key)
    if reconciliation.decision == "skip_already_succeeded":
        return CanaryUploadResult(
            decision="skipped_already_succeeded",
            youtube_video_id=reconciliation.existing_intent.youtube_video_id,
            reason=reconciliation.reason,
        )
    if reconciliation.decision == "hold_in_progress":
        return CanaryUploadResult(decision="held_in_progress", youtube_video_id=None, reason=reconciliation.reason)

    # decision == "proceed" — persist the intent BEFORE the real call so a
    # crash mid-upload leaves a visible in_progress record, not silence.
    intent = begin_upload_attempt(
        storage, request.video.video_id, idempotency_key, request.video.channel,
        prior_intent=reconciliation.existing_intent,
    )

    try:
        youtube_video_id = upload_fn(
            video_path=request.video_path,
            title=stripped["title"],
            description=stripped["description"],
            tags=stripped["tags"],
            channel=request.video.channel,
            privacy_status="unlisted",
        )
    except Exception as exc:  # noqa: BLE001
        complete_upload_attempt(storage, intent, succeeded=False, error=str(exc))
        return CanaryUploadResult(decision="blocked", youtube_video_id=None, reason=f"Upload failed: {exc}")

    complete_upload_attempt(storage, intent, succeeded=True, youtube_video_id=youtube_video_id)

    request.video.youtube_video_id = youtube_video_id
    request.video.upload_status = "uploaded"
    # Honest: no analytics have actually been fetched yet — UNAVAILABLE,
    # never an assumed/placeholder number (docs/v2/DATA_MODEL.md).
    request.video.analytics_status = DataState.UNAVAILABLE
    storage.put_video(request.video)

    return CanaryUploadResult(
        decision="uploaded", youtube_video_id=youtube_video_id,
        reason="Uploaded as unlisted for technical validation only — this does not measure audience response.",
    )
