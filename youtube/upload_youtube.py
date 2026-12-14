"""
youtube/upload_youtube.py
Uploads a video to YouTube using the Data API v3 with OAuth2 refresh token.
"""

import os
import time
from pathlib import Path
from typing import Any

import google.oauth2.credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from yt_metadata import (  # noqa: F401  (keyword_filename re-exported for pipeline/longform)
    clean_description, clean_tags, clean_title, filename_problem, keyword_filename,
)

YOUTUBE_API_SERVICE = "youtube"
YOUTUBE_API_VERSION = "v3"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MAX_RETRIES = 5
RETRIABLE_STATUS_CODES = {500, 502, 503, 504}


def _get_credentials(channel: str) -> google.oauth2.credentials.Credentials:
    """Build OAuth2 credentials for the specified channel."""
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token_env = f"YOUTUBE_REFRESH_TOKEN_{channel.upper()}"
    refresh_token = os.environ.get(refresh_token_env, "").strip()

    if not client_id or not client_secret or not refresh_token:
        raise EnvironmentError(
            f"Missing YouTube credentials for channel '{channel}'. "
            f"Ensure YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and "
            f"{refresh_token_env} are set."
        )

    return google.oauth2.credentials.Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )


def token_channel(channel: str) -> tuple[str, str] | None:
    """
    (channel_id, channel_title) of the YouTube channel that channel's refresh
    token is actually bound to, or None if it can't be checked (for example a
    token minted with the upload scope only). Brand-account tokens are bound to
    whichever channel was picked at the "choose an account" prompt, which is
    how Luxury's Shorts ended up on NDCH Tech in Nov 2026.
    """
    try:
        creds = _get_credentials(channel)
        creds = google.oauth2.credentials.Credentials(
            token=None,
            refresh_token=creds.refresh_token,
            token_uri=creds.token_uri,
            client_id=creds.client_id,
            client_secret=creds.client_secret,
            scopes=["https://www.googleapis.com/auth/youtube"],
        )
        youtube = build(YOUTUBE_API_SERVICE, YOUTUBE_API_VERSION, credentials=creds, cache_discovery=False)
        items = youtube.channels().list(part="snippet", mine=True).execute().get("items") or []
        if not items:
            return None
        return items[0]["id"], items[0]["snippet"]["title"]
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_youtube] Could not check which channel the {channel} token posts to: {exc}")
        return None


def _channel_category(channel: str) -> str:
    """YouTube category for a channel, from youtube_category_id in its channel
    YAML (e.g. "27" Education). Defaults to "22" People & Blogs."""
    try:
        import yaml
        cfg_path = Path(__file__).parent / "channels" / f"{channel}.yaml"
        cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
        value = str(cfg.get("youtube_category_id", "")).strip()
        if value.isdigit():
            return value
    except Exception:  # noqa: BLE001
        pass
    return "22"


def upload_video(
    video_path: str,
    title: str,
    description: str,
    tags: list[str],
    channel: str,
    privacy_status: str = "public",
    category_id: str | None = None,
    publish_at: str | None = None,
    is_short: bool = True,
    notify_subscribers: bool = True,
) -> str:
    """
    Upload a video to YouTube.

    Args:
        video_path:  Local path to the MP4 file. Its name must describe the
            video (filename_problem); keyword_filename(title) always passes.
        title:       Video title (must be under 100 chars; #Shorts added if missing).
        description: Video description with hashtags.
        tags:        List of SEO tags.
        channel:     Channel identifier: "finance", "tech", or "luxury".
        privacy_status: "public" (default, unchanged production behavior)
            | "unlisted" | "private". Added for youtube/v2/canary.py, which
            always passes "unlisted" — a technical-validation upload must
            never be publicly discoverable. Every existing caller
            (youtube/pipeline.py) omits this argument and keeps uploading
            public, exactly as before.

        publish_at: RFC 3339 UTC time ("2026-11-23T22:00:00Z"). When set, the
            video uploads as private and YouTube makes it public at that time,
            so processing and copyright/ad-suitability checks finish first.

        notify_subscribers: False keeps the upload out of subscribers'
            feeds and notifications. The pipeline passes False for rotation
            uploads (a topic posted on a channel that isn't its home), so the
            first viewers YouTube tests it on aren't subscribers who signed
            up for a different lane.

    Returns:
        YouTube video_id string.
    """
    if publish_at:
        privacy_status = "private"  # YouTube requires private for a scheduled publish
    if privacy_status not in ("public", "unlisted", "private"):
        raise ValueError(f"privacy_status must be 'public', 'unlisted', or 'private', got {privacy_status!r}")
    why = filename_problem(video_path, title)
    if why:  # hard rule: every uploaded file carries a descriptive name
        raise ValueError(f"not uploaded: {why}")

    # YouTube rejects the whole upload over bad metadata (angle brackets,
    # over-long title or tags), so clean it here for every caller.
    title = clean_title(title, is_short=is_short)
    description = clean_description(description)
    tags = clean_tags(tags)

    credentials = _get_credentials(channel)
    youtube = build(YOUTUBE_API_SERVICE, YOUTUBE_API_VERSION, credentials=credentials)

    body: dict[str, Any] = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id or _channel_category(channel),
        },
        "status": {
            "privacyStatus": privacy_status,
            "madeForKids": False,
            "selfDeclaredMadeForKids": False,
        },
    }
    if publish_at:
        body["status"]["publishAt"] = publish_at

    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    insert_request = youtube.videos().insert(
        part=",".join(body.keys()), body=body, media_body=media,
        notifySubscribers=bool(notify_subscribers),
    )

    video_id = _resumable_upload(insert_request)
    when = f" (scheduled public at {publish_at})" if publish_at else ""
    print(f"[upload_youtube] Uploaded video_id={video_id} to channel={channel}{when}")
    return video_id


def _resumable_upload(insert_request: Any) -> str:
    """Execute a resumable upload with retry logic for transient errors."""
    response = None
    error = None
    retry = 0

    while response is None:
        try:
            _status, response = insert_request.next_chunk()
            if response is not None and "id" in response:
                return response["id"]
        except HttpError as exc:
            if exc.resp.status in RETRIABLE_STATUS_CODES:
                error = exc
            else:
                raise
        except Exception as exc:  # noqa: BLE001
            error = exc

        if error is not None:
            retry += 1
            if retry > MAX_RETRIES:
                raise RuntimeError(f"Upload failed after {MAX_RETRIES} retries: {error}")
            wait = min(2**retry, 64)
            print(f"[upload_youtube] Transient error, retrying in {wait}s… ({error})")
            time.sleep(wait)
            error = None

    raise RuntimeError("Upload completed but no video_id returned.")


if __name__ == "__main__":
    import sys

    print("upload_youtube.py — called from pipeline.py")
    sys.exit(0)


def scheduled_publish_time(delay_minutes: int, now: "datetime | None" = None) -> str | None:
    """RFC 3339 UTC publish time `delay_minutes` from now, or None for immediate."""
    from datetime import datetime, timedelta, timezone
    if delay_minutes <= 0:
        return None
    now = now or datetime.now(timezone.utc)
    return (now + timedelta(minutes=delay_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
