"""
youtube/ab_test.py
Evaluates pending A/B title tests and feeds winners back into analytics.

Design:
  - pipeline.py registers a pending test in pending_ab_tests.json after each upload.
  - The ab_test_check.yml workflow calls this module every 6 hours via:
        python youtube/ab_test.py --check-pending
  - For every entry that is 24+ hours old and not yet evaluated, this module:
      1. Fetches the current view count from the YouTube Data API.
      2. Records the views against the title style used (a or b); the
         pipeline reads these results (youtube/title_test.py) to decide how
         often each style is used. Titles are no longer changed after upload:
         the old rule reverted title b whenever it had under 50 views, which
         threw away the test (most Shorts have under 50 views at 24 h, under
         either title) and dropped #Shorts from the title.
      3. Extracts winning-title keywords and injects them into analytics_{channel}.json
         so the 60% analytics bias in pipeline.py starts picking them up immediately.
      4. Marks the entry evaluated=True and writes the result to ab_test_log.jsonl.
"""

import argparse
import json
import os
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional

import google.oauth2.credentials
from googleapiclient.discovery import build
import requests

AB_LOG = Path(__file__).parent.parent / "ab_test_log.jsonl"
PENDING_AB_TESTS = Path(__file__).parent.parent / "pending_ab_tests.json"
ANALYTICS_DIR = Path(__file__).parent.parent

TEST_DURATION_HOURS = 24
MAX_WINNER_KEYWORDS = 5         # Keywords per winning title injected into analytics

SCOPES = ["https://www.googleapis.com/auth/youtube"]
REQUEST_TIMEOUT = 10


# ---------------------------------------------------------------------------
# Credentials
# ---------------------------------------------------------------------------

def _get_credentials(channel: str) -> google.oauth2.credentials.Credentials:
    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get(f"YOUTUBE_REFRESH_TOKEN_{channel.upper()}", "").strip()

    if not client_id or not client_secret or not refresh_token:
        raise EnvironmentError(f"Missing YouTube credentials for channel '{channel}'.")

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


# ---------------------------------------------------------------------------
# YouTube helpers
# ---------------------------------------------------------------------------

def _get_video_views(youtube: Any, video_id: str) -> Optional[int]:
    """
    View count, or None when it can't be read (auth/scope error, video not
    visible to this token). None must never be treated as "0 views": that
    is what made every evaluation since launch report 0 and blindly revert
    titles.
    """
    try:
        resp = youtube.videos().list(part="statistics", id=video_id).execute()
        items = resp.get("items", [])
        if items:
            return int(items[0]["statistics"].get("viewCount", 0))
        print(f"[ab_test] Video {video_id} not returned by the API — views unknown.")
    except Exception as exc:  # noqa: BLE001
        print(f"[ab_test] Could not fetch views for {video_id}: {exc}")
    return None


# ---------------------------------------------------------------------------
# Analytics feedback
# ---------------------------------------------------------------------------

_STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "is", "are", "was", "were", "how", "why", "what",
    "when", "you", "your", "my", "i", "this", "that", "it", "its",
    "from", "about", "up", "out", "if", "than", "as", "into",
}


def _extract_keywords(title: str, n: int = MAX_WINNER_KEYWORDS) -> list[str]:
    """Extract meaningful keywords from a winning title."""
    words = re.findall(r"\b[a-zA-Z]{4,}\b", title.lower())
    return [w for w in words if w not in _STOP_WORDS][:n]


def _inject_winning_keywords(channel: str, winning_title: str) -> None:
    """
    Add keywords from the winning title to analytics_{channel}.json top_topics.

    This closes the feedback loop: the 60% analytics bias in pipeline.py will
    start picking these topics in future runs.
    """
    analytics_path = ANALYTICS_DIR / f"analytics_{channel}.json"

    existing: dict[str, Any] = {}
    if analytics_path.exists():
        try:
            existing = json.loads(analytics_path.read_text())
        except Exception:  # noqa: BLE001
            existing = {}

    current_topics: list[str] = existing.get("top_topics", [])
    new_keywords = _extract_keywords(winning_title)

    # Prepend winners so they get picked first; deduplicate preserving order
    merged = list(dict.fromkeys(new_keywords + current_topics))
    existing["top_topics"] = merged

    analytics_path.write_text(json.dumps(existing, indent=2))
    print(f"[ab_test] Injected keywords {new_keywords} → analytics_{channel}.json")


# ---------------------------------------------------------------------------
# Discord notification
# ---------------------------------------------------------------------------

def _send_discord(message: str) -> None:
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return
    payload = {
        "embeds": [{"title": "🧪 A/B Test Result", "description": message, "color": 0x5865F2}]
    }
    try:
        requests.post(webhook_url, json=payload, timeout=REQUEST_TIMEOUT)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Single-test evaluation (no sleep — called when test is already mature)
# ---------------------------------------------------------------------------

def _evaluate_test(entry: dict[str, Any]) -> dict[str, Any]:
    """
    Evaluate one pending A/B test entry.

    Args:
        entry: Dict from pending_ab_tests.json.

    Returns:
        Updated entry dict with evaluation results filled in.
    """
    video_id = entry["video_id"]
    channel = entry["channel"]
    title_a = entry["title_a"]
    title_b = entry["title_b"]
    title_used = entry.get("title_used", "a")

    result: dict[str, Any] = {
        **entry,
        "evaluated": True,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "views": 0,
        "decision": "kept",
        "winning_title": title_a if title_used == "a" else title_b,
    }

    try:
        # Rotation experiment: the token is the channel the Short was posted to.
        credentials = _get_credentials(entry.get("upload_channel") or channel)
        youtube = build("youtube", "v3", credentials=credentials)

        views = _get_video_views(youtube, video_id)
        result["views"] = views

        if views is None:
            print(f"[ab_test] Views unavailable for {video_id} — leaving the title as is. "
                  f"If this repeats, re-authorize the {channel} channel (see youtube/get_refresh_token.py).")
            result["decision"] = "views_unavailable"
        else:
            current_title = title_b if title_used == "b" else title_a
            result["decision"] = "kept"
            result["winning_title"] = current_title
            print(f"[ab_test] Keeping '{current_title[:50]}' — {views} views.")

    except Exception as exc:  # noqa: BLE001
        result["error"] = str(exc)
        print(f"[ab_test] Error evaluating {video_id}: {exc}")

    # Feed winner keywords back into the analytics topic pool — only when the
    # decision was based on a real view count.
    if result.get("views") is not None and result["decision"] != "views_unavailable":
        try:
            _inject_winning_keywords(channel, result["winning_title"])
        except Exception as exc:  # noqa: BLE001
            print(f"[ab_test] Analytics injection failed (non-fatal): {exc}")

    # Append to ab_test_log.jsonl
    with AB_LOG.open("a") as fh:
        fh.write(json.dumps(result) + "\n")

    _send_discord(
        f"**[{channel.upper()}]** `{video_id}`\n"
        f"Decision: **{result['decision']}**\n"
        f"Winning title: {result['winning_title'][:80]}\n"
        f"Views at 24h: {result['views'] if result['views'] is not None else 'unavailable (re-auth needed)'}"
    )

    return result


# ---------------------------------------------------------------------------
# Batch evaluator — called by ab_test_check.yml
# ---------------------------------------------------------------------------

WEEK_SNAPSHOT_DAYS = 7
WEEK_SNAPSHOT_MAX_DAYS = 30  # don't backfill old Shorts: a 60-day count isn't a 7-day one


def record_week_views(entries: list[dict[str, Any]], now: datetime | None = None,
                      fetch=None) -> int:
    """Add views_7d to every evaluated Short that is 7-30 days old and has none yet.

    Day-1 views understate Shorts that pick up late (Dec 6 review: QR Code Scams
    0 -> 236, Erase Photo Location 26 -> 203), so reports judge on 7-day views.
    ``fetch(channel, video_id)`` returns views or None; one API client per channel.
    """
    now = now or datetime.now(timezone.utc)
    clients: dict[str, Any] = {}

    def _default_fetch(ch: str, vid: str) -> Optional[int]:
        if ch not in clients:
            clients[ch] = build("youtube", "v3", credentials=_get_credentials(ch))
        return _get_video_views(clients[ch], vid)

    fetch = fetch or _default_fetch
    count = 0
    for e in entries:
        if not e.get("evaluated") or e.get("views_7d") is not None:
            continue
        try:
            start = datetime.fromisoformat((e.get("public_at") or e["uploaded_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        age = (now - start).total_seconds() / 86400
        if not WEEK_SNAPSHOT_DAYS <= age <= WEEK_SNAPSHOT_MAX_DAYS:
            continue
        try:
            views = fetch(e.get("upload_channel") or e["channel"], e["video_id"])
        except Exception as exc:  # noqa: BLE001
            print(f"[ab_test] 7-day views failed for {e.get('video_id')}: {exc}")
            continue
        if views is None:
            continue
        e["views_7d"] = views
        e["views_7d_age_days"] = round(age, 1)
        count += 1
    return count


RETENTION_FROM = "2026-12-08"   # voice report baseline; older Shorts aren't backfilled
RETENTION_WINDOW_DAYS = 7       # publish day plus 7
RETENTION_READ_AFTER_DAYS = 11  # YouTube Analytics lags 2-3 days behind
RETENTION_READ_MAX_DAYS = 60


def _fetch_viewed_pct(client, video_id: str, start: str, end: str) -> Optional[float]:
    resp = client.reports().query(
        ids="channel==MINE", startDate=start, endDate=end,
        metrics="views,averageViewPercentage", filters=f"video=={video_id}",
    ).execute()
    rows = resp.get("rows") or []
    return float(rows[0][1]) if rows and rows[0][0] else None


def record_week_retention(entries: list[dict[str, Any]], now: datetime | None = None,
                          fetch=None) -> int:
    """Add viewed_pct_7d (average percent watched, first 8 days) once per Short.

    Views swing with the topic; percent watched says whether people stay, which is
    what the voice and script-structure tests need. ``fetch(channel, id, start, end)``
    returns a percentage or None.
    """
    now = now or datetime.now(timezone.utc)
    clients: dict[str, Any] = {}

    def _default_fetch(ch: str, vid: str, start: str, end: str) -> Optional[float]:
        if ch not in clients:
            clients[ch] = build("youtubeAnalytics", "v2", credentials=_get_credentials(ch))
        return _fetch_viewed_pct(clients[ch], vid, start, end)

    fetch = fetch or _default_fetch
    count = 0
    for e in entries:
        if e.get("viewed_pct_7d") is not None or str(e.get("uploaded_at", "")) < RETENTION_FROM:
            continue
        try:
            start = datetime.fromisoformat((e.get("public_at") or e["uploaded_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue
        if not RETENTION_READ_AFTER_DAYS <= (now - start).total_seconds() / 86400 <= RETENTION_READ_MAX_DAYS:
            continue
        first = start.date()
        last = first + timedelta(days=RETENTION_WINDOW_DAYS)
        try:
            pct = fetch(e.get("upload_channel") or e["channel"], e["video_id"], first.isoformat(), last.isoformat())
        except Exception as exc:  # noqa: BLE001
            print(f"[ab_test] percent watched failed for {e.get('video_id')}: {exc}")
            continue
        if pct is None:
            continue
        e["viewed_pct_7d"] = round(pct, 1)
        count += 1
    return count


def check_pending_tests() -> None:
    """
    Read pending_ab_tests.json, evaluate any tests that are 24+ hours old,
    and write the updated entries back.
    """
    if not PENDING_AB_TESTS.exists():
        print("[ab_test] pending_ab_tests.json not found — nothing to evaluate.")
        return

    try:
        entries: list[dict[str, Any]] = json.loads(PENDING_AB_TESTS.read_text())
    except Exception as exc:
        print(f"[ab_test] Could not read pending_ab_tests.json: {exc}")
        return

    cutoff = datetime.now(timezone.utc) - timedelta(hours=TEST_DURATION_HOURS)
    evaluated_count = 0

    for i, entry in enumerate(entries):
        if entry.get("evaluated"):
            continue
        try:
            # Scheduled Shorts go public later than they upload; time the test from public_at.
            uploaded_at = datetime.fromisoformat((entry.get("public_at") or entry["uploaded_at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError):
            continue

        if uploaded_at > cutoff:
            hours_remaining = (uploaded_at + timedelta(hours=TEST_DURATION_HOURS) - datetime.now(timezone.utc)).seconds // 3600
            print(
                f"[ab_test] Skipping {entry['video_id']} — "
                f"test matures in ~{hours_remaining}h."
            )
            continue

        print(f"\n[ab_test] Evaluating {entry['video_id']} (channel={entry['channel']})…")
        entries[i] = _evaluate_test(entry)
        evaluated_count += 1

    snapshot_count = record_week_views(entries)
    retention_count = record_week_retention(entries)

    PENDING_AB_TESTS.write_text(json.dumps(entries, indent=2))
    print(f"\n[ab_test] Done. Evaluated {evaluated_count} test(s), {snapshot_count} 7-day snapshot(s), "
          f"{retention_count} percent-watched reading(s).")

    # Sync updated pending tests to Vercel KV (non-fatal)
    try:
        from kv_sync import update_pending_ab_tests
        update_pending_ab_tests(entries)
    except Exception as exc:  # noqa: BLE001
        print(f"[ab_test] KV sync failed (non-fatal): {exc}")


# ---------------------------------------------------------------------------
# Legacy single-run entry point (kept for manual use)
# ---------------------------------------------------------------------------

def run_ab_test(
    video_id: str,
    title_a: str,
    title_b: str,
    channel: str,
    title_used: str | None = None,
) -> dict[str, Any]:
    """
    Evaluate a single A/B test immediately (no sleep).

    Intended for manual invocation or testing. In normal operation the
    pipeline registers tests via pending_ab_tests.json and check_pending_tests()
    evaluates them 24h later.
    """
    entry: dict[str, Any] = {
        "video_id": video_id,
        "title_a": title_a,
        "title_b": title_b,
        "channel": channel,
        "title_used": title_used or "a",
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
        "evaluated": False,
    }
    return _evaluate_test(entry)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NDCH A/B Test Evaluator")
    parser.add_argument(
        "--check-pending",
        action="store_true",
        help="Evaluate all pending tests that are 24+ hours old.",
    )
    args = parser.parse_args()

    if args.check_pending:
        check_pending_tests()
    else:
        print("ab_test.py — pass --check-pending to evaluate pending tests.")
