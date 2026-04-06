"""
youtube/ab_test.py
Evaluates A/B title tests on uploaded YouTube videos.

At upload time, one of the two generated titles is chosen at random.
24 hours later, this module checks view performance and logs the result.
"""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import google.oauth2.credentials
from googleapiclient.discovery import build

AB_LOG = Path(__file__).parent.parent / "ab_test_log.jsonl"
TEST_DURATION_HOURS = 24
SCOPES = ["https://www.googleapis.com/auth/youtube"]


def _get_credentials(channel: str) -> google.oauth2.credentials.Credentials:
    """Build OAuth2 credentials for the given channel."""
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token_env = f"YOUTUBE_REFRESH_TOKEN_{channel.upper()}"
    refresh_token = os.environ.get(refresh_token_env, "").strip()

    if not client_id or not client_secret or not refresh_token:
        raise EnvironmentError(
            f"Missing YouTube credentials for channel '{channel}'."
        )

    return google.oauth2.credentials.Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )


def _get_video_views(youtube: Any, video_id: str) -> int:
    """Fetch the current view count for a video."""
    try:
        resp = youtube.videos().list(part="statistics", id=video_id).execute()
        items = resp.get("items", [])
        if items:
            return int(items[0]["statistics"].get("viewCount", 0))
    except Exception as exc:  # noqa: BLE001
        print(f"[ab_test] Could not fetch views for {video_id}: {exc}")
    return 0


def _update_video_title(youtube: Any, video_id: str, new_title: str) -> bool:
    """Update the title of a YouTube video."""
    try:
        # First fetch current snippet to preserve other fields
        resp = youtube.videos().list(part="snippet", id=video_id).execute()
        items = resp.get("items", [])
        if not items:
            return False
        snippet = items[0]["snippet"]
        snippet["title"] = new_title[:100]

        youtube.videos().update(
            part="snippet",
            body={"id": video_id, "snippet": snippet},
        ).execute()
        print(f"[ab_test] Updated title → '{new_title[:60]}'")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[ab_test] Failed to update title: {exc}")
        return False


def _log_result(record: dict[str, Any]) -> None:
    """Append a test result to the JSONL log."""
    with AB_LOG.open("a") as fh:
        fh.write(json.dumps(record) + "\n")


def run_ab_test(
    video_id: str,
    title_a: str,
    title_b: str,
    channel: str,
    title_used: str | None = None,
) -> dict[str, Any]:
    """
    Evaluate an A/B title test after TEST_DURATION_HOURS.

    The calling code (pipeline.py) randomly picks title_a or title_b at upload time
    and passes whichever was used as title_used. After 24 hours this function checks
    views and logs the outcome.

    Args:
        video_id:    YouTube video ID.
        title_a:     Primary title variant.
        title_b:     Alternate title variant.
        channel:     Channel identifier.
        title_used:  Which title was actually used at upload ("a" or "b").
                     Defaults to "a" if not provided.

    Returns:
        dict with test result details.
    """
    title_used = title_used or "a"
    wait_seconds = TEST_DURATION_HOURS * 3600
    print(f"[ab_test] Waiting {TEST_DURATION_HOURS}h before evaluating video {video_id}…")
    time.sleep(wait_seconds)

    result: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "video_id": video_id,
        "channel": channel,
        "title_a": title_a,
        "title_b": title_b,
        "title_used": title_used,
        "views": 0,
        "decision": "kept",
        "winning_title": title_a if title_used == "a" else title_b,
    }

    try:
        credentials = _get_credentials(channel)
        youtube = build("youtube", "v3", credentials=credentials)

        views = _get_video_views(youtube, video_id)
        result["views"] = views

        # Baseline heuristic: if title_b was used, compare against typical view counts.
        # In practice, run two videos with the same topic on alternate days and compare.
        # Here: if title_b views are below a minimum threshold, revert to title_a.
        MIN_VIEWS_TO_KEEP_B = 50
        if title_used == "b" and views < MIN_VIEWS_TO_KEEP_B:
            print(f"[ab_test] Low views ({views}). Reverting to title_a.")
            _update_video_title(youtube, video_id, title_a)
            result["decision"] = "reverted_to_a"
            result["winning_title"] = title_a
        else:
            current_title = title_b if title_used == "b" else title_a
            result["decision"] = "kept"
            result["winning_title"] = current_title
            print(f"[ab_test] Keeping '{current_title[:50]}' with {views} views.")

    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)
        print(f"[ab_test] Error during test: {exc}")

    _log_result(result)
    return result


if __name__ == "__main__":
    import sys

    print("ab_test.py — called from pipeline.py after upload.")
    sys.exit(0)
