"""
bandwidth/health_check.py
Checks that money4band docker containers are running.
Sends a Discord alert if any are down.
Exits with code 1 if any container is down (for CI gates).

The containers run on the machine where money4band was set up, never on a
fresh GitHub-hosted runner. On a GitHub-hosted runner there is nothing to
check, so the script says so and exits 0 instead of raising a false alarm.
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import requests

EXPECTED_CONTAINERS = [
    "honeygain",
    "earnapp",
    "pawns",
    "packetstream",
    "peer2profit",
    "repocket",
    "traffmonetizer",
]

REQUEST_TIMEOUT = 10


def get_running_containers() -> list[str]:
    """Return list of currently running container names (lowercased)."""
    try:
        result = subprocess.run(
            ["docker", "ps", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            check=True,
        )
        return [name.strip().lower() for name in result.stdout.splitlines() if name.strip()]
    except subprocess.CalledProcessError as exc:
        print(f"[health_check] ERROR: docker ps failed: {exc}")
        return []
    except FileNotFoundError:
        print("[health_check] ERROR: docker not found on PATH.")
        return []


def check_containers() -> tuple[list[str], list[str]]:
    """
    Compare expected containers against running containers.

    Returns:
        (running, stopped) — lists of container name strings
    """
    running_names = get_running_containers()
    running: list[str] = []
    stopped: list[str] = []

    for name in EXPECTED_CONTAINERS:
        # Check if any running container name contains the expected name
        matched = any(name in running_name for running_name in running_names)
        if matched:
            running.append(name)
        else:
            stopped.append(name)

    return running, stopped


def send_discord_alert(stopped: list[str]) -> None:
    """Post a Discord alert if any containers are down."""
    webhook_url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("[health_check] DISCORD_WEBHOOK_URL not set — skipping alert.")
        return

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    containers_list = "\n".join(f"  ❌ {c}" for c in stopped)
    payload = {
        "content": None,
        "embeds": [
            {
                "title": "🚨 BANDWIDTH HEALTH ALERT",
                "description": (
                    f"The following containers are **down** at {now}:\n\n"
                    f"{containers_list}\n\n"
                    "Run `docker compose up -d --remove-orphans` in `~/money4band` to restart."
                ),
                "color": 0xFF0000,
            }
        ],
    }
    try:
        resp = requests.post(webhook_url, json=payload, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        print("[health_check] Discord alert sent.")
    except Exception as exc:  # noqa: BLE001
        print(f"[health_check] WARNING: failed to send Discord alert: {exc}")


def on_github_hosted_runner() -> bool:
    """True on a GitHub-hosted runner (GitHub sets RUNNER_ENVIRONMENT there)."""
    return os.environ.get("RUNNER_ENVIRONMENT", "").strip().lower() == "github-hosted"


def main() -> None:
    """Entry point — check containers and exit 1 if any are down."""
    if on_github_hosted_runner():
        print(
            "[health_check] Skipped: this is a GitHub-hosted runner, which never has the "
            "money4band containers. Run this on the machine that hosts them (set the "
            "RUNNER_LABEL repo variable to that self-hosted runner)."
        )
        sys.exit(0)

    running, stopped = check_containers()

    print()
    print("╔══════════════════════════════════════╗")
    print("  🐳 BANDWIDTH CONTAINER HEALTH CHECK")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("╚══════════════════════════════════════╝")

    for name in running:
        print(f"  ✅ {name}")
    for name in stopped:
        print(f"  ❌ {name}")

    print()

    if stopped:
        print(f"[health_check] {len(stopped)} container(s) are DOWN: {', '.join(stopped)}")
        send_discord_alert(stopped)
        sys.exit(1)
    else:
        print(f"[health_check] All {len(running)} expected containers are running. ✅")
        sys.exit(0)


if __name__ == "__main__":
    main()
