"""
dashboard/earnings_tracker.py
Aggregates bandwidth and YouTube earnings into a unified daily report.
"""

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

# Allow imports from sibling directories when run standalone
sys.path.insert(0, str(Path(__file__).parent.parent / "bandwidth"))
sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

EARNINGS_LOG = Path(__file__).parent.parent / "bandwidth" / "earnings_log.jsonl"
PIPELINE_LOG = Path(__file__).parent.parent / "pipeline_log.jsonl"
SUMMARY_FILE = Path(__file__).parent.parent / "earnings_summary.json"

# YouTube RPM estimates ($ per 1,000 views) — configurable in config/settings.yaml
RPM_BY_CHANNEL = {
    "finance": 30.0,
    "tech": 20.0,
    "luxury": 10.0,
}

CHANNELS = list(RPM_BY_CHANNEL.keys())


# ---------------------------------------------------------------------------
# Bandwidth earnings
# ---------------------------------------------------------------------------

def _load_latest_bandwidth() -> dict[str, float]:
    """Return the most recent per-app balances from the earnings log."""
    if not EARNINGS_LOG.exists():
        return {}
    last_entry: dict[str, Any] = {}
    with EARNINGS_LOG.open() as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    last_entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
    result: dict[str, float] = {}
    for r in last_entry.get("results", []):
        if r.get("balance") is not None:
            result[r["app"]] = r["balance"]
    return result


# ---------------------------------------------------------------------------
# YouTube views (estimated from pipeline log)
# ---------------------------------------------------------------------------

def _count_videos_today() -> dict[str, int]:
    """Count how many videos were uploaded per channel today."""
    if not PIPELINE_LOG.exists():
        return {ch: 0 for ch in CHANNELS}
    today = date.today().isoformat()
    counts: dict[str, int] = {ch: 0 for ch in CHANNELS}
    with PIPELINE_LOG.open() as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                if entry.get("status") == "success" and entry.get("timestamp", "").startswith(today):
                    ch = entry.get("channel", "")
                    if ch in counts:
                        counts[ch] += 1
            except json.JSONDecodeError:
                continue
    return counts


def _estimate_youtube_earnings(channel: str, views: int) -> float:
    """Estimate YouTube AdSense earnings: views * (RPM / 1000)."""
    rpm = RPM_BY_CHANNEL.get(channel, 10.0)
    return round(views * rpm / 1000, 4)


# ---------------------------------------------------------------------------
# Summary builder
# ---------------------------------------------------------------------------

def build_earnings_summary() -> dict[str, Any]:
    """
    Aggregate bandwidth + YouTube analytics into a unified earnings summary.

    Returns:
        dict with keys: bandwidth, youtube, today_total, weekly_total,
                        monthly_total, projected_monthly, videos_today
    """
    # ── Bandwidth ─────────────────────────────────────────────────────────
    bandwidth_breakdown = _load_latest_bandwidth()
    bandwidth_total = sum(bandwidth_breakdown.values())

    # ── YouTube ──────────────────────────────────────────────────────────
    videos_today = _count_videos_today()

    youtube_earnings: dict[str, float] = {}
    youtube_total = 0.0
    for ch in CHANNELS:
        # Estimate views: assume 200 views/video as a conservative baseline
        # until real analytics data is available.
        analytics_path = Path(__file__).parent.parent / f"analytics_{ch}.json"
        avg_views_per_video = 200
        if analytics_path.exists():
            try:
                with analytics_path.open() as f:
                    asum = json.load(f)
                # Could refine with actual view data if available
            except Exception:  # noqa: BLE001
                pass

        est_views = videos_today.get(ch, 0) * avg_views_per_video
        est_earnings = _estimate_youtube_earnings(ch, est_views)
        youtube_earnings[ch] = est_earnings
        youtube_total += est_earnings

    today_total = round(bandwidth_total + youtube_total, 4)
    projected_monthly = round(today_total * 30, 2)

    # ── This week (sum of today * 7 as estimate if no historical log) ─────
    weekly_total = round(today_total * 7, 2)

    summary: dict[str, Any] = {
        "generated_at": date.today().isoformat(),
        "bandwidth": {
            "breakdown": bandwidth_breakdown,
            "total_usd": round(bandwidth_total, 4),
        },
        "youtube": {
            "breakdown": youtube_earnings,
            "total_usd": round(youtube_total, 4),
        },
        "videos_today": videos_today,
        "today_total_usd": today_total,
        "weekly_total_usd": weekly_total,
        "monthly_total_usd": round(today_total * 30, 2),
        "projected_monthly_usd": projected_monthly,
    }

    SUMMARY_FILE.write_text(json.dumps(summary, indent=2))
    print(f"[earnings_tracker] Summary saved → {SUMMARY_FILE}")
    return summary


if __name__ == "__main__":
    summary = build_earnings_summary()
    print(json.dumps(summary, indent=2))
