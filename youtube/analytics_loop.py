"""
youtube/analytics_loop.py
Fetches YouTube Analytics for each channel and identifies winning topics.
"""

import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import google.oauth2.credentials
from googleapiclient.discovery import build

ANALYTICS_DIR = Path(__file__).parent.parent
SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
LOOKBACK_DAYS = 30
TOP_N = 5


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
        # No `scopes=` on purpose: pinning scopes here makes Google reject the
        # refresh with `invalid_scope` whenever the stored refresh token was
        # granted a different scope set (e.g. upload-only). Without it, the
        # refresh returns whatever the token was actually granted. SCOPES is
        # kept as documentation of what this module needs.
    )


def _extract_keywords(title: str) -> list[str]:
    """Extract meaningful keywords from a video title."""
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "is", "are", "was", "were", "how", "why", "what",
        "when", "you", "your", "my", "i", "this", "that", "it", "its",
        "from", "about", "up", "out", "if", "than", "as", "into",
    }
    words = re.findall(r"\b[a-zA-Z]{4,}\b", title.lower())
    return [w for w in words if w not in stop_words][:5]


def get_analytics_summary(channel: str) -> dict[str, Any]:
    """
    Fetch YouTube Analytics for the past 30 days and identify top performers.

    Args:
        channel: Channel identifier ("finance", "tech", "luxury").

    Returns:
        dict with keys: top_topics, avg_ctr, avg_view_duration, top_video_titles
        Returns an empty summary if API credentials are not available.
    """
    empty_summary: dict[str, Any] = {
        "top_topics": [],
        "avg_ctr": 0.0,
        "avg_view_duration": 0.0,
        "top_video_titles": [],
    }

    try:
        credentials = _get_credentials(channel)
    except EnvironmentError as exc:
        print(f"[analytics_loop] {exc} — returning empty summary.")
        return empty_summary

    try:
        youtube = build("youtube", "v3", credentials=credentials)
        analytics = build("youtubeAnalytics", "v2", credentials=credentials)

        # Get channel ID
        channels_resp = youtube.channels().list(part="id", mine=True).execute()
        channel_items = channels_resp.get("items", [])
        if not channel_items:
            print("[analytics_loop] No channel found — returning empty summary.")
            return empty_summary
        channel_id = channel_items[0]["id"]

        # Date range
        end_date = date.today().isoformat()
        start_date = (date.today() - timedelta(days=LOOKBACK_DAYS)).isoformat()

        # Fetch analytics
        analytics_resp = analytics.reports().query(
            ids=f"channel=={channel_id}",
            startDate=start_date,
            endDate=end_date,
            # clickThroughRate is not a YouTube Analytics API metric (the 400 that broke
            # this loop). averageViewPercentage is: how much of each Short people watch,
            # the retention signal that matters most for Shorts.
            metrics="views,averageViewDuration,averageViewPercentage",
            dimensions="video",
            sort="-views",
            maxResults=TOP_N,
        ).execute()

        rows = analytics_resp.get("rows", [])
        if not rows:
            print("[analytics_loop] No analytics rows returned — new channel?")
            return empty_summary

        video_ids = [row[0] for row in rows]
        views_list = [row[1] for row in rows]
        avg_view_durations = [row[2] for row in rows]
        view_pcts = [row[3] for row in rows] if len(rows[0]) > 3 else []

        # Get video titles
        videos_resp = youtube.videos().list(
            part="snippet",
            id=",".join(video_ids),
        ).execute()
        titles = {
            item["id"]: item["snippet"]["title"]
            for item in videos_resp.get("items", [])
        }

        top_titles = [titles.get(vid_id, "") for vid_id in video_ids]

        # Extract topic keywords
        all_keywords: list[str] = []
        for title in top_titles:
            all_keywords.extend(_extract_keywords(title))

        avg_vd = sum(avg_view_durations) / len(avg_view_durations) if avg_view_durations else 0.0
        avg_view_pct = sum(view_pcts) / len(view_pcts) if view_pcts else 0.0

        summary: dict[str, Any] = {
            "top_topics": list(dict.fromkeys(all_keywords)),  # deduplicated
            "avg_ctr": 0.0,  # impressions CTR is not available from the Analytics API
            "avg_view_percentage": round(avg_view_pct, 2),
            "avg_view_duration": round(avg_vd, 2),
            "top_video_titles": top_titles,
        }

        # Save to file
        out_path = ANALYTICS_DIR / f"analytics_{channel}.json"
        with out_path.open("w") as fh:
            json.dump(summary, fh, indent=2)
        print(f"[analytics_loop] Saved analytics → {out_path}")

        # Sync to Vercel KV (non-fatal)
        try:
            from kv_sync import update_analytics
            update_analytics(channel, summary)
        except Exception as exc:  # noqa: BLE001
            print(f"[analytics_loop] KV sync failed (non-fatal): {exc}")

        return summary

    except Exception as exc:  # noqa: BLE001
        print(f"[analytics_loop] Error fetching analytics: {exc}")
        return empty_summary


if __name__ == "__main__":
    import sys

    channel = sys.argv[1] if len(sys.argv) > 1 else "finance"
    summary = get_analytics_summary(channel)
    print(json.dumps(summary, indent=2))
