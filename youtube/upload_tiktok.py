"""
youtube/upload_tiktok.py
Cross-posts videos to TikTok using the Content Posting API v2.
"""

import os

import requests

TIKTOK_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
TIKTOK_STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
REQUEST_TIMEOUT = 30


def upload_to_tiktok(video_path: str, description: str, channel: str) -> bool:
    """
    Upload a video to TikTok for the specified channel.

    Uses TikTok Content Posting API v2 (FILE_UPLOAD method).
    Returns False gracefully if the access token is not configured.

    Args:
        video_path:  Local path to the MP4 file.
        description: Caption text for the TikTok post.
        channel:     Channel identifier: "finance", "tech", or "luxury".

    Returns:
        True on success, False on failure or missing credentials.
    """
    token_env = f"TIKTOK_ACCESS_TOKEN_{channel.upper()}"
    access_token = os.environ.get(token_env, "").strip()

    if not access_token:
        print(f"[upload_tiktok] {token_env} not set — skipping TikTok upload.")
        return False

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }

    # Step 1: Initialise upload
    try:
        init_payload = {
            "post_info": {
                "title": description[:2200],  # TikTok caption limit
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
                "video_cover_timestamp_ms": 1000,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": os.path.getsize(video_path),
                "chunk_size": os.path.getsize(video_path),
                "total_chunk_count": 1,
            },
        }

        init_resp = requests.post(
            TIKTOK_INIT_URL, json=init_payload, headers=headers, timeout=REQUEST_TIMEOUT
        )
        init_resp.raise_for_status()
        init_data = init_resp.json().get("data", {})
        publish_id = init_data.get("publish_id")
        upload_url = init_data.get("upload_url")

        if not publish_id or not upload_url:
            print(f"[upload_tiktok] Unexpected init response: {init_resp.text}")
            return False

    except Exception as exc:  # noqa: BLE001
        print(f"[upload_tiktok] Init request failed: {exc}")
        return False

    # Step 2: Upload file
    try:
        file_size = os.path.getsize(video_path)
        upload_headers = {
            "Content-Type": "video/mp4",
            "Content-Length": str(file_size),
            "Content-Range": f"bytes 0-{file_size - 1}/{file_size}",
        }
        with open(video_path, "rb") as fh:
            upload_resp = requests.put(
                upload_url, data=fh, headers=upload_headers, timeout=120
            )
        upload_resp.raise_for_status()
        print(f"[upload_tiktok] File uploaded. publish_id={publish_id}")
        return True

    except Exception as exc:  # noqa: BLE001
        print(f"[upload_tiktok] File upload failed: {exc}")
        return False


if __name__ == "__main__":
    import sys

    print("upload_tiktok.py — called from pipeline.py")
    sys.exit(0)
