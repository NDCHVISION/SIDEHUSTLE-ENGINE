"""
youtube/upload_instagram.py
Cross-posts videos to Instagram Reels using the Graph API.

Video hosting strategy (checked in order):
  1. INSTAGRAM_VIDEO_HOST_URL_{CHANNEL} env var  — manually-managed CDN / static host
  2. S3 auto-upload via s3_upload.py             — requires AWS_* env vars
  3. Skip with a clear error message             — neither configured

After a successful publish the S3 object is deleted to avoid storage accumulation.
"""

import os
import time

import requests

GRAPH_BASE = "https://graph.facebook.com/v19.0"
REQUEST_TIMEOUT = 30
# Instagram needs time to transcode the video before publishing
TRANSCODE_WAIT_SECONDS = 20


def _get_ig_user_id(access_token: str) -> str | None:
    """Retrieve the Instagram Business account user ID linked to the page token."""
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


def _resolve_video_url(video_path: str, channel: str) -> tuple[str | None, bool]:
    """
    Resolve a publicly accessible URL for the video.

    Returns:
        (url, uploaded_to_s3) — url is None if no hosting is available.
        uploaded_to_s3 is True when s3_upload was used (caller should delete after publish).
    """
    # Priority 1: static host URL configured via env
    host_env = f"INSTAGRAM_VIDEO_HOST_URL_{channel.upper()}"
    video_host_base = os.environ.get(host_env, "").strip()
    if video_host_base:
        filename = os.path.basename(video_path)
        return f"{video_host_base.rstrip('/')}/{filename}", False

    # Priority 2: auto-upload to S3 and get a pre-signed URL
    try:
        from s3_upload import upload_and_presign
        url = upload_and_presign(video_path)
        if url:
            return url, True
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] S3 upload attempt failed: {exc}")

    return None, False


def upload_to_instagram(video_path: str, caption: str, channel: str) -> bool:
    """
    Upload a video as an Instagram Reel for the specified channel.

    Uses the two-step Instagram Graph API:
      1. Create media container  →  container_id
      2. Publish the container

    Args:
        video_path:  Local path to the MP4 file.
        caption:     Caption text (truncated to 2200 chars per IG limit).
        channel:     Channel identifier: "finance", "tech", or "luxury".

    Returns:
        True on successful publish, False on failure or missing credentials.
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

    video_url, uploaded_to_s3 = _resolve_video_url(video_path, channel)
    if not video_url:
        print(
            "[upload_instagram] No video hosting available. "
            "Set INSTAGRAM_VIDEO_HOST_URL_{CHANNEL} or configure AWS_* credentials for S3. "
            "Skipping."
        )
        return False

    # ── Step 1: Create media container ───────────────────────────────────────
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

    # Wait for Instagram to transcode the video
    time.sleep(TRANSCODE_WAIT_SECONDS)

    # ── Step 2: Publish ───────────────────────────────────────────────────────
    published = False
    try:
        publish_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": container_id, "access_token": access_token},
            timeout=REQUEST_TIMEOUT,
        )
        publish_resp.raise_for_status()
        media_id = publish_resp.json().get("id")
        print(f"[upload_instagram] Published Reel media_id={media_id} channel={channel}")
        published = True
    except Exception as exc:  # noqa: BLE001
        print(f"[upload_instagram] Publish failed: {exc}")

    # ── Cleanup S3 object if we uploaded it ──────────────────────────────────
    if uploaded_to_s3:
        try:
            from s3_upload import delete_from_s3
            delete_from_s3(video_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[upload_instagram] S3 cleanup failed (non-fatal): {exc}")

    return published


if __name__ == "__main__":
    import sys
    print("upload_instagram.py — called from pipeline.py")
    sys.exit(0)
