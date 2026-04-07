"""
youtube/upload_instagram.py
Cross-posts videos to Instagram Reels using the Graph API.
"""

import os
import time

import requests

GRAPH_BASE = "https://graph.facebook.com/v19.0"
REQUEST_TIMEOUT = 30


def _get_ig_user_id(access_token: str) -> str | None:
    """Retrieve the Instagram Business account user ID."""
    try:
        resp = requests.get(
            f"{GRAPH_BASE}/me/accounts",
            params={"access_token": access_token, "fields": "instagram_business_account"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        pages = resp.json().get("data", [])
        for page in pages:
            ig = page.get("instagram_business_account", {})
            if ig.get("id"):
                return ig["id"]
        return None
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Could not get IG user ID: {exc}")
        return None


def upload_to_instagram(video_path: str, caption: str, channel: str) -> bool:
    """
    Upload a video as an Instagram Reel for the specified channel.

    Uses the two-step Instagram Graph API:
    1. Create media container (returns container_id)
    2. Publish the container

    NOTE: The video must be hosted at a publicly accessible URL.
    For GitHub Actions, host the video temporarily (e.g. via a pre-signed S3 URL
    or a publicly accessible CDN). Set INSTAGRAM_VIDEO_HOST_URL_{CHANNEL} to the
    base URL where videos are temporarily accessible.

    Returns True on success, False on failure or missing credentials.

    Args:
        video_path:  Local path to the MP4 file.
        caption:     Caption text for the Instagram post.
        channel:     Channel identifier: "finance", "tech", or "luxury".
    """
    token_env = f"INSTAGRAM_ACCESS_TOKEN_{channel.upper()}"
    access_token = os.environ.get(token_env, "").strip()

    if not access_token:
        print(f"[upload_instagram] {token_env} not set — skipping Instagram upload.")
        return False

    ig_user_id = _get_ig_user_id(access_token)
    if not ig_user_id:
        print("[upload_instagram] Could not determine IG user ID — skipping.")
        return False

    # The Graph API requires a publicly accessible video URL, not a local path.
    host_env = f"INSTAGRAM_VIDEO_HOST_URL_{channel.upper()}"
    video_host_base = os.environ.get(host_env, "").strip()
    if not video_host_base:
        print(
            f"[upload_instagram] {host_env} not set. "
            "Provide a publicly accessible base URL for the video. Skipping."
        )
        return False

    video_filename = os.path.basename(video_path)
    video_url = f"{video_host_base.rstrip('/')}/{video_filename}"

    # Step 1: Create media container
    try:
        container_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption[:2200],
                "share_to_feed": "true",
                "access_token": access_token,
            },
            timeout=REQUEST_TIMEOUT,
        )
        container_resp.raise_for_status()
        container_id = container_resp.json().get("id")
        if not container_id:
            print(f"[upload_instagram] No container ID returned: {container_resp.text}")
            return False
        print(f"[upload_instagram] Container created: {container_id}")
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Container creation failed: {exc}")
        return False

    # Wait for processing (Instagram needs time to transcode)
    time.sleep(15)

    # Step 2: Publish
    try:
        publish_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": container_id, "access_token": access_token},
            timeout=REQUEST_TIMEOUT,
        )
        publish_resp.raise_for_status()
        media_id = publish_resp.json().get("id")
        print(f"[upload_instagram] Published Reel media_id={media_id} on channel={channel}")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Publish failed: {exc}")
        return False


if __name__ == "__main__":
    import sys

    print("upload_instagram.py — called from pipeline.py")
    sys.exit(0)
