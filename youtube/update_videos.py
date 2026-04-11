"""
youtube/update_videos.py
One-time utility to clean up existing YouTube video descriptions.

Removes affiliate links and promotional CTAs from all uploaded videos,
replacing them with a generic educational channel description.

Usage:
    python youtube/update_videos.py --channel finance --dry-run   # preview changes
    python youtube/update_videos.py --channel finance              # apply changes
    python youtube/update_videos.py --all                          # all channels
"""

import argparse
import os
import re
import sys
from pathlib import Path

# Allow running from repo root or youtube/ dir
sys.path.insert(0, str(Path(__file__).parent))

from upload_youtube import _get_authenticated_service  # type: ignore[import]

CHANNELS = ["finance", "tech", "luxury"]

# Patterns that indicate affiliate / promotional content
AFFILIATE_PATTERNS = [
    r"https?://[^\s]+referral[^\s]*",
    r"https?://[^\s]+affiliate[^\s]*",
    r"https?://[^\s]+join/[^\s]*",
    r"https?://[^\s]+invite[^\s]*",
    r"https?://[^\s]+share[^\s]*",
    r"https?://acorns\.com[^\s]*",
    r"https?://fundrise\.com[^\s]*",
    r"https?://coinbase\.com[^\s]*",
    r"https?://robinhood\.com[^\s]*",
    r"https?://nordvpn\.com[^\s]*",
    r"https?://masterclass\.com[^\s]*",
    r"https?://audible\.com[^\s]*",
    r"https?://manscaped\.com[^\s]*",
    r"https?://fiverr\.com[^\s]*",
    r"https?://hostinger\.com[^\s]*",
    r"Get \$?\d+[\s\w]*free[^\.\n]*",
    r"Use code [A-Z0-9]+[^\.\n]*",
    r"Link in bio[^\.\n]*",
    r"link in (the )?bio[^\.\n]*",
    r"Sign up (?:now |today )?(?:for )?free[^\.\n]*",
    r"#[Aa]d\b",
    r"#[Ss]ponsor(?:ed)?\b",
]

GENERIC_OUTRO = (
    "Follow for more educational content on finance, tech, and lifestyle. "
    "New videos posted daily."
)

HASHTAGS_BY_CHANNEL = {
    "finance": "#PersonalFinance #MoneyTips #FinancialFreedom #InvestingForBeginners #WealthBuilding",
    "tech":    "#TechTips #Productivity #AI #TechNews #LearnTech",
    "luxury":  "#LuxuryLifestyle #LifestyleTips #Motivation #Success #LevelUp",
}


def _clean_description(description: str, channel: str) -> str:
    """Remove affiliate links and promo lines, append clean outro."""
    cleaned = description

    # Remove affiliate URLs and promo phrases line by line
    lines = cleaned.split("\n")
    clean_lines = []
    for line in lines:
        skip = False
        for pattern in AFFILIATE_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                skip = True
                break
        if not skip:
            clean_lines.append(line)

    cleaned = "\n".join(clean_lines).strip()

    # Remove trailing empty lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    # Append generic outro + hashtags if not already present
    hashtags = HASHTAGS_BY_CHANNEL.get(channel, "")
    if GENERIC_OUTRO not in cleaned:
        cleaned = f"{cleaned}\n\n{GENERIC_OUTRO}\n\n{hashtags}"

    return cleaned.strip()


def _list_channel_videos(service, channel: str) -> list[dict]:
    """Return all uploads for this channel."""
    # Get the uploads playlist ID from the channel
    channels_resp = service.channels().list(
        part="contentDetails",
        mine=True,
    ).execute()

    items = channels_resp.get("items", [])
    if not items:
        print(f"[update_videos] No channel found for {channel}")
        return []

    uploads_playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    # Page through all videos
    videos = []
    page_token = None
    while True:
        pl_resp = service.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_playlist,
            maxResults=50,
            pageToken=page_token,
        ).execute()

        for item in pl_resp.get("items", []):
            videos.append({"video_id": item["contentDetails"]["videoId"]})

        page_token = pl_resp.get("nextPageToken")
        if not page_token:
            break

    return videos


def _get_video_details(service, video_id: str) -> dict | None:
    """Fetch title + description for a video."""
    resp = service.videos().list(
        part="snippet",
        id=video_id,
    ).execute()
    items = resp.get("items", [])
    if not items:
        return None
    return items[0]["snippet"]


def _update_video_description(service, video_id: str, snippet: dict) -> None:
    """Write updated snippet back to YouTube."""
    service.videos().update(
        part="snippet",
        body={
            "id": video_id,
            "snippet": snippet,
        },
    ).execute()


def process_channel(channel: str, dry_run: bool = False) -> None:
    """Clean up all video descriptions for one channel."""
    print(f"\n{'='*55}")
    print(f"  Processing channel: {channel.upper()}")
    print(f"  Mode: {'DRY RUN (no changes written)' if dry_run else 'LIVE'}")
    print(f"{'='*55}\n")

    service = _get_authenticated_service(channel)
    videos  = _list_channel_videos(service, channel)
    print(f"[update_videos] Found {len(videos)} videos\n")

    changed = 0
    for v in videos:
        vid = v["video_id"]
        snippet = _get_video_details(service, vid)
        if not snippet:
            continue

        original_desc = snippet.get("description", "")
        clean_desc    = _clean_description(original_desc, channel)

        if clean_desc == original_desc:
            print(f"  ✓ {vid} — no changes needed")
            continue

        print(f"  ✎ {vid} — '{snippet.get('title', '')[:50]}'")
        if dry_run:
            print(f"    BEFORE: {repr(original_desc[:120])}")
            print(f"    AFTER:  {repr(clean_desc[:120])}")
        else:
            snippet["description"] = clean_desc
            _update_video_description(service, vid, snippet)
            print(f"    → Description updated")

        changed += 1

    print(f"\n[update_videos] {changed}/{len(videos)} videos {'would be' if dry_run else ''} updated for {channel}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean affiliate mentions from YouTube descriptions")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--channel", choices=CHANNELS, help="Single channel to process")
    group.add_argument("--all", action="store_true", help="Process all channels")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing to YouTube",
    )
    args = parser.parse_args()

    channels = CHANNELS if args.all else [args.channel]
    for ch in channels:
        process_channel(ch, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
