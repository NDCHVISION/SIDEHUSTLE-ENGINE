"""
dashboard/report_generator.py
Generates and posts a formatted earnings report to Discord.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).parent))
from earnings_tracker import build_earnings_summary

SUMMARY_FILE = Path(__file__).parent.parent / "earnings_summary.json"
REQUEST_TIMEOUT = 10

BANDWIDTH_APPS = [
    "Honeygain",
    "EarnApp",
    "Pawns.app",
    "Repocket",
    "TraffMonetizer",
]

YOUTUBE_CHANNELS = {
    "finance": "NDCH Finance",
    "tech": "NDCH Tech",
    "luxury": "NDCH Luxury",
}


def _fmt(amount: float | None) -> str:
    """Format a dollar amount."""
    if amount is None:
        return "$0.00"
    return f"${amount:.2f}"


def build_report_text(summary: dict[str, Any]) -> str:
    """Build the formatted earnings report string."""
    bw = summary.get("bandwidth", {})
    bw_breakdown = bw.get("breakdown", {})
    bw_total = bw.get("total_usd", 0.0)

    yt = summary.get("youtube", {})
    yt_breakdown = yt.get("breakdown", {})
    yt_total = yt.get("total_usd", 0.0)

    today_total = summary.get("today_total_usd", 0.0)
    projected = summary.get("projected_monthly_usd", 0.0)

    videos_today = summary.get("videos_today", {})
    total_videos = sum(videos_today.values())

    lines = [
        "💰 **NDCH EARNINGS REPORT**",
        "━━━━━━━━━━━━━━━━━━━━━",
        "📡 **BANDWIDTH APPS**",
    ]

    for app in BANDWIDTH_APPS:
        balance = bw_breakdown.get(app)
        icon = "✅" if balance is not None and balance > 0 else "⏭️"
        lines.append(f"  {icon} {app:<20} {_fmt(balance):>10}")

    lines += [
        f"  **Subtotal:** {_fmt(bw_total):>10}",
        "",
        "📺 **YOUTUBE** *(est. from views)*",
    ]

    for ch_key, ch_name in YOUTUBE_CHANNELS.items():
        est = yt_breakdown.get(ch_key, 0.0)
        lines.append(f"  💹 {ch_name:<20} {_fmt(est):>10}")

    lines += [
        f"  **Subtotal:** {_fmt(yt_total):>10}",
        "",
        "━━━━━━━━━━━━━━━━━━━━━",
        f"💵 **TODAY TOTAL:**     {_fmt(today_total):>10}",
        f"📈 **MONTHLY PROJ:**    {_fmt(projected):>10}",
        f"🎯 **VIDEOS POSTED:**   {total_videos} today",
        "━━━━━━━━━━━━━━━━━━━━━",
    ]

    return "\n".join(lines)


def post_to_discord(report_text: str) -> bool:
    """Post the report as a Discord embed. Returns True on success."""
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("[report_generator] DISCORD_WEBHOOK_URL not set — printing report only.")
        print(report_text)
        return False

    payload = {
        "content": None,
        "embeds": [
            {
                "title": "💰 NDCH EARNINGS REPORT",
                "description": report_text,
                "color": 0x00FF88,
            }
        ],
    }

    try:
        resp = requests.post(webhook_url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        print("[report_generator] Discord report posted ✅")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[report_generator] Discord post failed: {exc}")
        return False


def main() -> None:
    """Build the earnings summary and post to Discord."""
    summary = build_earnings_summary()
    report_text = build_report_text(summary)
    print(report_text)
    post_to_discord(report_text)


if __name__ == "__main__":
    main()
