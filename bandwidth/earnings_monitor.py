"""
bandwidth/earnings_monitor.py
Polls bandwidth-app APIs and writes a unified earnings log.

Each checker reads its token from environment variables.
One app failure never stops the others.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

EARNINGS_LOG = Path(__file__).parent / "earnings_log.jsonl"
REQUEST_TIMEOUT = 15  # seconds


# ---------------------------------------------------------------------------
# Individual app checkers
# ---------------------------------------------------------------------------

def check_honeygain() -> dict[str, Any]:
    """Fetch Honeygain balance using Bearer token."""
    token = os.environ.get("HONEYGAIN_BEARER", "").strip()
    if not token:
        return {"app": "Honeygain", "status": "skipped", "balance": None}
    try:
        resp = requests.get(
            "https://dashboard.honeygain.com/api/v1/users/balances",
            headers={"Authorization": f"Bearer {token}"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        # Response: {"data": {"realtime_usd": 1.23, ...}}
        balance = data.get("data", {}).get("realtime_usd", 0.0)
        return {"app": "Honeygain", "status": "ok", "balance": float(balance)}
    except Exception as exc:  # noqa: BLE001
        return {"app": "Honeygain", "status": "error", "balance": None, "error": str(exc)}


def check_earnapp() -> dict[str, Any]:
    """Fetch EarnApp balance using Bearer token."""
    token = os.environ.get("EARNAPP_BEARER", "").strip()
    if not token:
        return {"app": "EarnApp", "status": "skipped", "balance": None}
    try:
        resp = requests.get(
            "https://earnapp.com/dashboard/api/money",
            headers={"Authorization": f"Bearer {token}"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        balance = data.get("balance", 0.0)
        return {"app": "EarnApp", "status": "ok", "balance": float(balance)}
    except Exception as exc:  # noqa: BLE001
        return {"app": "EarnApp", "status": "error", "balance": None, "error": str(exc)}


def check_pawns() -> dict[str, Any]:
    """Fetch Pawns.app balance using Bearer token."""
    token = os.environ.get("PAWNS_BEARER", "").strip()
    if not token:
        return {"app": "Pawns.app", "status": "skipped", "balance": None}
    try:
        resp = requests.get(
            "https://pawns.app/api/v1/user/balance",
            headers={"Authorization": f"Bearer {token}"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        balance = data.get("balance", 0.0)
        return {"app": "Pawns.app", "status": "ok", "balance": float(balance)}
    except Exception as exc:  # noqa: BLE001
        return {"app": "Pawns.app", "status": "error", "balance": None, "error": str(exc)}


def check_repocket() -> dict[str, Any]:
    """Fetch Repocket balance using x-api-key header."""
    api_key = os.environ.get("REPOCKET_APIKEY", "").strip()
    if not api_key:
        return {"app": "Repocket", "status": "skipped", "balance": None}
    try:
        resp = requests.get(
            "https://app.repocket.co/api/balance",
            headers={"x-api-key": api_key},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        balance = data.get("balance", 0.0)
        return {"app": "Repocket", "status": "ok", "balance": float(balance)}
    except Exception as exc:  # noqa: BLE001
        return {"app": "Repocket", "status": "error", "balance": None, "error": str(exc)}


def check_traffmonetizer() -> dict[str, Any]:
    """Fetch TraffMonetizer balance using Bearer token."""
    token = os.environ.get("TRAFFMONETIZER_BEARER", "").strip()
    if not token:
        return {"app": "TraffMonetizer", "status": "skipped", "balance": None}
    try:
        resp = requests.get(
            "https://traffmonetizer.com/api/v1/client/balance",
            headers={"Authorization": f"Bearer {token}"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        balance = data.get("balance", 0.0)
        return {"app": "TraffMonetizer", "status": "ok", "balance": float(balance)}
    except Exception as exc:  # noqa: BLE001
        return {"app": "TraffMonetizer", "status": "error", "balance": None, "error": str(exc)}


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------

CHECKERS = [
    check_honeygain,
    check_earnapp,
    check_pawns,
    check_repocket,
    check_traffmonetizer,
]


def poll_all() -> dict[str, Any]:
    """
    Poll all bandwidth apps and return a unified earnings dict.

    Returns:
        dict with keys: timestamp, results (list), total_usd
    """
    results = [checker() for checker in CHECKERS]
    total = sum(r["balance"] for r in results if r.get("balance") is not None)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "total_usd": round(total, 4),
    }


def save_to_log(earnings: dict[str, Any]) -> None:
    """Append earnings snapshot to JSONL log file."""
    with EARNINGS_LOG.open("a") as fh:
        fh.write(json.dumps(earnings) + "\n")


def print_table(earnings: dict[str, Any]) -> None:
    """Print a formatted earnings table to stdout."""
    print()
    print("╔══════════════════════════════════════╗")
    print("  📡 BANDWIDTH EARNINGS SNAPSHOT")
    print(f"  {earnings['timestamp']}")
    print("╚══════════════════════════════════════╝")
    for r in earnings["results"]:
        status_icon = {"ok": "✅", "skipped": "⏭️ ", "error": "❌"}.get(r["status"], "?")
        bal = f"${r['balance']:.4f}" if r.get("balance") is not None else "N/A"
        print(f"  {status_icon} {r['app']:<20} {bal:>10}")
        if r.get("error"):
            print(f"     ⚠ {r['error']}")
    print("  " + "─" * 34)
    print(f"  {'TOTAL':<20} ${earnings['total_usd']:.4f}")
    print()


def main() -> None:
    """Standalone entry point: poll all apps and log results."""
    earnings = poll_all()
    print_table(earnings)
    save_to_log(earnings)

    # Sync to Vercel KV (non-fatal)
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
        from kv_sync import push_earnings
        push_earnings(earnings)
    except Exception as exc:  # noqa: BLE001
        print(f"[earnings_monitor] KV sync failed (non-fatal): {exc}")


if __name__ == "__main__":
    main()
