"""
youtube/instagram_token.py
Instagram (Instagram Login) access tokens for each channel.

Instagram user tokens last 60 days and can be refreshed once they are a day
old. The GitHub secret INSTAGRAM_ACCESS_TOKEN_{CHANNEL} seeds a channel; the
weekly refresh (python youtube/instagram_token.py --refresh, run by
.github/workflows/instagram_token_refresh.yml) swaps it for a fresh 60-day
token and stores it in Upstash Redis under ``instagram_token:{channel}``.
Readers take the Redis copy first, then the secret.

Without Redis configured the refresh still runs but can't save the new token,
so the seed secret must be replaced by hand before it expires (it says so).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

import requests

GRAPH_ROOT = "https://graph.instagram.com"
REQUEST_TIMEOUT = 30
CHANNELS = ("finance", "tech", "luxury")


def _redis() -> tuple[str, str] | None:
    url = os.environ.get("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
    tok = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    return (url, tok) if url and tok else None


def _key(channel: str) -> str:
    return f"instagram_token:{channel.lower()}"


def _redis_get(channel: str) -> dict[str, Any] | None:
    cfg = _redis()
    if not cfg:
        return None
    try:
        resp = requests.post(cfg[0], headers={"Authorization": f"Bearer {cfg[1]}"},
                             json=["GET", _key(channel)], timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        raw = resp.json().get("result")
        return json.loads(raw) if raw else None
    except Exception as exc:  # noqa: BLE001
        print(f"[instagram_token] Redis read failed (non-fatal): {type(exc).__name__}")
        return None


def _redis_set(channel: str, record: dict[str, Any]) -> bool:
    cfg = _redis()
    if not cfg:
        return False
    try:
        resp = requests.post(cfg[0], headers={"Authorization": f"Bearer {cfg[1]}"},
                             json=["SET", _key(channel), json.dumps(record)], timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[instagram_token] Redis write failed: {type(exc).__name__}")
        return False


def get_token(channel: str) -> str:
    """Newest token for the channel: Redis copy first, then the seed secret."""
    stored = _redis_get(channel)
    if stored and stored.get("access_token"):
        return str(stored["access_token"])
    return os.environ.get(f"INSTAGRAM_ACCESS_TOKEN_{channel.upper()}", "").strip()


def get_user_id(token: str) -> str:
    """The Instagram professional account ID the token belongs to."""
    resp = requests.get(f"{GRAPH_ROOT}/me", params={"fields": "user_id,username", "access_token": token},
                        timeout=REQUEST_TIMEOUT)
    if not resp.ok:
        raise RuntimeError(f"token check failed: {resp.text[:200]}")
    data = resp.json()
    uid = data.get("user_id") or data.get("id")
    if not uid:
        raise RuntimeError("token check returned no user_id")
    return str(uid)


def refresh(channel: str) -> str:
    """Refresh one channel's token; returns a one-line status (never the token)."""
    token = get_token(channel)
    if not token:
        return f"{channel}: no token, skipped"
    resp = requests.get(f"{GRAPH_ROOT}/refresh_access_token",
                        params={"grant_type": "ig_refresh_token", "access_token": token},
                        timeout=REQUEST_TIMEOUT)
    if not resp.ok:
        return f"{channel}: REFRESH FAILED ({resp.status_code}) — replace INSTAGRAM_ACCESS_TOKEN_{channel.upper()}"
    data = resp.json()
    new = data.get("access_token")
    days = int(data.get("expires_in") or 0) // 86400
    if not new:
        return f"{channel}: REFRESH FAILED (no token returned)"
    saved = _redis_set(channel, {
        "access_token": new,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
        "expires_in_days": days,
    })
    if not saved:
        return (f"{channel}: refreshed ({days} days) but NOT saved — Redis not configured; "
                f"the seed secret still expires on its own date")
    return f"{channel}: refreshed, good for {days} days"


if __name__ == "__main__":
    if "--refresh" not in sys.argv:
        print("usage: python youtube/instagram_token.py --refresh")
        raise SystemExit(2)
    lines = [refresh(ch) for ch in CHANNELS]
    print("\n".join(lines))
    raise SystemExit(1 if any("FAILED" in ln or "NOT saved" in ln for ln in lines) else 0)
