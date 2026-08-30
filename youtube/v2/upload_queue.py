"""
youtube/v2/upload_queue.py
Finance publish-pacing mission (2026-08-29): lets the existing, already-
scheduled daily_upload.yml job consume one pre-rendered v2 video per day
instead of always generating fresh content — the direct fix for "we don't
want the videos to post all at once."

Design, deliberately small:
  - The 6 finished v2 Finance videos live as private GitHub Release assets
    (release tag `v2-finance-upload-queue`, NOT public — this repo is
    private, so the release is only visible to collaborators, exactly
    like committing the files would be, just without repo bloat).
  - `youtube/v2/config/upload_queue.json` is a plain, git-tracked list of
    queue entries (one per queued video). No new service, no new
    database — reuses the exact same "commit a JSON file back to the
    repo" pattern daily_upload.yml's own commit-logs job already uses for
    pipeline_log.jsonl / pending_ab_tests.json.
  - `youtube/pipeline.py`'s run_pipeline() checks this queue FIRST (see
    that file's own comment at the top of run_pipeline): if there's a
    pending entry for the channel it's running, it uploads that instead
    of generating anything new, and returns early. Since the daily cron
    only fires once a day, this naturally produces one-queued-video-per-
    day pacing — no new scheduling logic needed.
  - Ordinary (non-queue) days are completely unaffected: an empty or
    exhausted queue means run_pipeline() falls straight through to its
    existing generate-fresh-content behavior, unchanged.

This module intentionally does NOT touch the real YouTube upload call
itself — it reuses youtube/upload_youtube.py's existing upload_video()
(public by default, the same function youtube/pipeline.py already calls)
so a queued upload behaves identically to a freshly-generated one from
YouTube's perspective.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

QUEUE_PATH = Path(__file__).parent / "config" / "upload_queue.json"
RELEASE_TAG = "v2-finance-upload-queue"
RELEASE_REPO = "NDCHVISION/SIDEHUSTLE-ENGINE"

STATUS_PENDING = "pending"
STATUS_UPLOADED = "uploaded"
STATUS_FAILED = "failed"


def load_queue(path: Path = QUEUE_PATH) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        # A corrupted queue file must never silently block or duplicate
        # uploads — treat it as empty (falls through to normal generation)
        # rather than crashing the whole daily pipeline over a JSON typo.
        return []


def save_queue(queue: list[dict[str, Any]], path: Path = QUEUE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(queue, indent=2), encoding="utf-8")


def channel_has_v2_queue_history(channel: str, path: Path = QUEUE_PATH) -> bool:
    """
    True if this channel has EVER had a queue entry (any status) — i.e.
    v2 has taken over publishing for this channel. Used by
    youtube/pipeline.py to decide what an empty/exhausted queue means:
    for a channel v2 has taken over, empty means "nothing approved to
    publish right now," not "fall back to the legacy generator." A
    channel that has never had a queue entry (e.g. tech/luxury, which
    have no v2 pipeline yet) is unaffected — this returns False for them,
    and run_pipeline() keeps its original, unchanged legacy-generation
    behavior.
    """
    return any(e.get("channel") == channel for e in load_queue(path))


def pop_next_queued_video(channel: str, path: Path = QUEUE_PATH) -> Optional[dict[str, Any]]:
    """
    Returns the first STATUS_PENDING entry for `channel`, in queue order —
    does not mutate the file. The caller marks it uploaded (or failed)
    only after the real upload attempt actually resolves, so a crash
    between popping and uploading never loses or duplicates an entry.
    """
    for entry in load_queue(path):
        if entry.get("channel") == channel and entry.get("status") == STATUS_PENDING:
            return entry
    return None


def download_queued_asset(entry: dict[str, Any], dest_dir: Path) -> str:
    """
    Downloads this entry's video from the private GitHub Release via the
    `gh` CLI (already authenticated on GitHub-hosted runners via
    GITHUB_TOKEN — no new credential required). Returns the local path.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / entry["asset_name"]
    subprocess.run(
        [
            "gh", "release", "download", entry.get("release_tag", RELEASE_TAG),
            "--repo", RELEASE_REPO,
            "--pattern", entry["asset_name"],
            "--dir", str(dest_dir),
            "--clobber",
        ],
        check=True,
    )
    if not dest_path.is_file():
        raise RuntimeError(f"gh release download reported success but {dest_path} is missing")
    return str(dest_path)


def mark_uploaded(entry: dict[str, Any], youtube_video_id: str, path: Path = QUEUE_PATH) -> None:
    queue = load_queue(path)
    for e in queue:
        if e.get("video_id") == entry.get("video_id"):
            e["status"] = STATUS_UPLOADED
            e["youtube_video_id"] = youtube_video_id
            e["uploaded_at"] = datetime.now(timezone.utc).isoformat()
    save_queue(queue, path)


def mark_failed(entry: dict[str, Any], error: str, path: Path = QUEUE_PATH) -> None:
    """
    Left STATUS_PENDING is deliberately NOT used here — a failed entry
    goes to STATUS_FAILED so the same broken entry isn't retried forever
    on every subsequent daily run, silently blocking fresh-content
    generation for that channel indefinitely. A human can requeue it
    (set status back to "pending") once the underlying problem is fixed.
    """
    queue = load_queue(path)
    for e in queue:
        if e.get("video_id") == entry.get("video_id"):
            e["status"] = STATUS_FAILED
            e["error"] = error
            e["failed_at"] = datetime.now(timezone.utc).isoformat()
    save_queue(queue, path)
