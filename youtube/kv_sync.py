"""
youtube/kv_sync.py
Syncs pipeline events to Vercel KV (Upstash Redis) via REST API.

All writes are intentionally non-fatal — a KV outage never stops the pipeline.

Required env vars (GitHub Secrets + Vercel project env):
    UPSTASH_REDIS_REST_URL    — e.g. https://your-db.upstash.io
    UPSTASH_REDIS_REST_TOKEN  — Upstash REST bearer token

KV data model:
    pipeline:runs                        LIST  max 200  — all pipeline run entries
    pipeline:channel:{ch}:last           STRING        — latest run per channel
    pipeline:ab_tests                    STRING        — JSON array of pending tests
    pipeline:analytics:{ch}             STRING        — latest analytics per channel
    pipeline:earnings:snapshots          LIST  max 48   — earnings history (8/day × 6d)
    pipeline:earnings:latest             STRING        — most recent earnings snapshot
"""

import json
import os
from typing import Any

import requests

# KV key constants
_RUNS_KEY           = "pipeline:runs"
_RUNS_MAX           = 200
_AB_TESTS_KEY       = "pipeline:ab_tests"
_EARNINGS_KEY       = "pipeline:earnings:snapshots"
_EARNINGS_MAX       = 48
_EARNINGS_LATEST    = "pipeline:earnings:latest"

REQUEST_TIMEOUT = 8


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _config() -> tuple[str, str] | tuple[None, None]:
    """Return (url, token) or (None, None) if not configured."""
    url   = os.environ.get("UPSTASH_REDIS_REST_URL",   "").strip().rstrip("/")
    token = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "").strip()
    if not url or not token:
        return None, None
    return url, token


def _exec(commands: list[list[Any]]) -> bool:
    """
    Execute multiple commands in a single Upstash pipeline request.
    Returns True on success, False on any failure (always non-fatal to callers).
    """
    url, token = _config()
    if not url:
        return False   # KV not configured — skip silently
    try:
        resp = requests.post(
            f"{url}/pipeline",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type":  "application/json",
            },
            data=json.dumps(commands),
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[kv_sync] Write failed (non-fatal): {type(exc).__name__}: {exc}")
        return False


# ---------------------------------------------------------------------------
# Public write functions — called by pipeline modules
# ---------------------------------------------------------------------------

def push_pipeline_run(log_entry: dict[str, Any]) -> None:
    """
    Append a pipeline run to the runs list and update the per-channel last-run key.
    Keeps the list capped at _RUNS_MAX entries (LTRIM).
    """
    channel = log_entry.get("channel", "unknown")
    encoded = json.dumps(log_entry)
    _exec([
        ["LPUSH", _RUNS_KEY, encoded],
        ["LTRIM", _RUNS_KEY, "0", str(_RUNS_MAX - 1)],
        ["SET",   f"pipeline:channel:{channel}:last", encoded],
    ])


def update_pending_ab_tests(pending: list[dict[str, Any]]) -> None:
    """Overwrite the full pending A/B tests array in KV."""
    _exec([
        ["SET", _AB_TESTS_KEY, json.dumps(pending)],
    ])


def update_analytics(channel: str, summary: dict[str, Any]) -> None:
    """Store the latest analytics summary for a channel."""
    _exec([
        ["SET", f"pipeline:analytics:{channel}", json.dumps(summary)],
    ])


def push_earnings(snapshot: dict[str, Any]) -> None:
    """
    Push a bandwidth earnings snapshot to the history list and update the
    latest-snapshot key. History capped at _EARNINGS_MAX entries.
    """
    encoded = json.dumps(snapshot)
    _exec([
        ["LPUSH", _EARNINGS_KEY,  encoded],
        ["LTRIM", _EARNINGS_KEY,  "0", str(_EARNINGS_MAX - 1)],
        ["SET",   _EARNINGS_LATEST, encoded],
    ])
