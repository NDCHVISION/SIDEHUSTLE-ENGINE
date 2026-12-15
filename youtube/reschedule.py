"""
youtube/reschedule.py
Move a scheduled (private + publishAt) video to a new go-public time.

It only touches videos that are still scheduled: a video that is already
public, or private with no publish time, is left alone. Privacy stays
private; YouTube makes it public at the new time.

Usage (times are Central, as in docs/longform_releases.md):
    python youtube/reschedule.py --channel luxury --video-id wYO3FrcWYks --to "2026-12-20 10:00" --dry-run
    python youtube/reschedule.py --channel luxury --video-id wYO3FrcWYks --to "2026-12-20 10:00"
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).parent))

CT = ZoneInfo("America/Chicago")
CHANNELS = ("finance", "tech", "luxury")

# Fields YouTube returns in `status` but refuses (or ignores) on update.
READ_ONLY_STATUS = ("uploadStatus", "failureReason", "rejectionReason", "madeForKids")


def to_utc(ct: str) -> str:
    """'2026-12-20 10:00' (Central) -> '2026-12-20T16:00:00Z'."""
    when = datetime.strptime(ct.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=CT)
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def problem(status: dict, new_utc: str, now: datetime | None = None) -> str | None:
    """None if the video can be moved to new_utc; else why not."""
    now = now or datetime.now(timezone.utc)
    if status.get("privacyStatus") != "private" or not status.get("publishAt"):
        return f"not scheduled (privacy {status.get('privacyStatus')!r}, publishAt {status.get('publishAt')!r})"
    if _parse_utc(status["publishAt"]) <= now:
        return f"its publish time {status['publishAt']} has already passed"
    if _parse_utc(new_utc) <= now:
        return f"the new time {new_utc} is in the past"
    return None


READBACK_WAITS = (0, 10, 20, 30)


def moved(status: dict, new_utc: str) -> bool:
    """True if the video is still private and now has the new publish time."""
    at = status.get("publishAt")
    return status.get("privacyStatus") == "private" and bool(at) and _parse_utc(at) == _parse_utc(new_utc)


def new_status(status: dict, new_utc: str) -> dict:
    """The status body to send: same settings, new publishAt, still private."""
    body = {k: v for k, v in status.items() if k not in READ_ONLY_STATUS}
    body["privacyStatus"] = "private"
    body["publishAt"] = new_utc
    return body


def youtube_service(channel: str):
    """YouTube Data API client for one channel (same credentials as the uploader)."""
    # The uploader's credentials ask for the upload scope only, which can't read
    # or edit a video's status. Ask for the full youtube scope, as longform.py does.
    import google.oauth2.credentials  # type: ignore[import]
    from googleapiclient.discovery import build  # type: ignore[import]

    from upload_youtube import _get_credentials  # type: ignore[import]

    c = _get_credentials(channel)
    creds = google.oauth2.credentials.Credentials(
        token=None, refresh_token=c.refresh_token, token_uri=c.token_uri,
        client_id=c.client_id, client_secret=c.client_secret,
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--channel", required=True, choices=CHANNELS)
    ap.add_argument("--video-id", required=True)
    ap.add_argument("--to", required=True, help='new go-public time, Central: "YYYY-MM-DD HH:MM"')
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    new_utc = to_utc(args.to)
    service = youtube_service(args.channel)
    items = service.videos().list(part="status,snippet", id=args.video_id).execute().get("items", [])
    if not items:
        print(f"::error::{args.video_id} not found on {args.channel}")
        return 1
    status, title = items[0]["status"], items[0]["snippet"]["title"]
    why = problem(status, new_utc)
    if why:
        print(f"::error::{args.video_id} ({title}) not moved: {why}")
        return 1

    print(f"{args.video_id} {title!r}: {status['publishAt']} -> {new_utc} ({args.to} CT)")
    if args.dry_run:
        print("dry run: nothing changed")
        return 0

    resp = service.videos().update(part="status", body={"id": args.video_id, "status": new_status(status, new_utc)}).execute()
    print(f"update answered: {resp.get('status', {}).get('privacyStatus')} / {resp.get('status', {}).get('publishAt')}")
    # A read right after the update can still return the old time for a short
    # while (seen Dec 14: both moves read back stale, then showed the new time a
    # minute later), so read back a few times before calling it a failure.
    check: dict = {}
    for wait in READBACK_WAITS:
        time.sleep(wait)
        check = service.videos().list(part="status", id=args.video_id).execute()["items"][0]["status"]
        if moved(check, new_utc):
            break
    if not moved(check, new_utc):
        print(f"::error::{args.video_id} still reads back as {check.get('privacyStatus')} / {check.get('publishAt')}")
        return 1
    print(f"done: {args.video_id} now goes public {args.to} CT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
