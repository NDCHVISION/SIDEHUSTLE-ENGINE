"""
youtube/daily_guard.py
Decides which channels a Daily Upload run should post, so the workflow can
have several schedule slots and still post each channel once a day.

GitHub delays scheduled runs by hours and sometimes drops them (no scheduled
run started on Nov 23 or Nov 24, 2026). Daily Upload now has backup slots;
this guard makes the extra slots safe:

  * Manual runs (workflow_dispatch) post every channel, or only the channel
    picked in the run's "channel" input (e.g. tech for an extra Tech Short).
  * A scheduled run posts a channel only if
      - it is 06:00-21:59 Central (a slot GitHub delays past the evening
        is skipped instead of posting in the middle of the night),
      - that channel has no successful upload yet today (Central day,
        from pipeline_log.jsonl on main), and
      - that channel has been attempted fewer than MAX_ATTEMPTS times
        today by earlier runs, so a failing channel gets one retry, not
        one per slot (each attempt can spend on voice and script calls).

Stdlib only: the decide job runs before any dependencies are installed.

Usage (in the workflow):
    python3 youtube/daily_guard.py --event "$GITHUB_EVENT_NAME" --log pipeline_log.jsonl
Writes finance=, tech=, luxury= and any= to $GITHUB_OUTPUT.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CHANNELS = ("finance", "tech", "luxury")
WINDOW_HOURS = (6, 22)          # Central; run between 06:00 and 21:59
MAX_ATTEMPTS = 2                # first try + one retry per channel per day
WORKFLOW_FILE = "daily_upload.yml"

try:
    from zoneinfo import ZoneInfo

    CENTRAL = ZoneInfo("America/Chicago")
except Exception:  # noqa: BLE001  (no tz database: fixed CST offset)
    CENTRAL = timezone(timedelta(hours=-6))


def central(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(CENTRAL)


def parse_ts(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def posted_today(log_lines: Iterable[str], today: date) -> set[str]:
    """Channels (niches) with a successful upload logged on this Central day."""
    done: set[str] = set()
    for line in log_lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("status") != "success":
            continue
        if row.get("kind") == "longform_teaser":  # a teaser for a long-form is not the day's Short
            continue
        ts = parse_ts(str(row.get("timestamp", "")))
        if ts and central(ts).date() == today and row.get("channel") in CHANNELS:
            done.add(row["channel"])
    return done


def decide(
    event: str,
    now: datetime,
    posted: set[str],
    attempts: dict[str, int],
    only: str = "all",
) -> tuple[dict[str, bool], str]:
    """Which channels to run, and why (one line for the job log)."""
    if event != "schedule":
        pick = (only or "all").strip().lower()
        if pick in CHANNELS:
            return {c: c == pick for c in CHANNELS}, f"{event} run: posting {pick} only"
        return {c: True for c in CHANNELS}, f"{event} run: posting every channel"
    local = central(now)
    if not WINDOW_HOURS[0] <= local.hour < WINDOW_HOURS[1]:
        return {c: False for c in CHANNELS}, (
            f"{local:%H:%M} Central is outside the posting window "
            f"{WINDOW_HOURS[0]:02d}:00-{WINDOW_HOURS[1]:02d}:00; a later slot will post"
        )
    plan: dict[str, bool] = {}
    notes = []
    for c in CHANNELS:
        if c in posted:
            plan[c] = False
            notes.append(f"{c}: already posted today")
        elif attempts.get(c, 0) >= MAX_ATTEMPTS:
            plan[c] = False
            notes.append(f"{c}: tried {attempts[c]} times today, waiting for a fix")
        else:
            plan[c] = True
            notes.append(f"{c}: posting (attempt {attempts.get(c, 0) + 1})")
    return plan, "; ".join(notes)


# ---------------------------------------------------------------------------
# Earlier attempts today, from the Actions API
# ---------------------------------------------------------------------------

def _api(url: str, token: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def attempts_from_runs(runs: list[dict], jobs_by_run: dict[int, list[dict]], today: date, current_run_id: int | None) -> dict[str, int]:
    """Count, per channel, earlier runs today whose channel job actually ran."""
    counts = {c: 0 for c in CHANNELS}
    for run in runs:
        rid = run.get("id")
        if rid == current_run_id:
            continue
        created = parse_ts(str(run.get("created_at", "")))
        if not created or central(created).date() != today:
            continue
        for job in jobs_by_run.get(rid, []):
            name = job.get("name")
            if name in counts and job.get("conclusion") in ("success", "failure"):
                counts[name] += 1
    return counts


def fetch_attempts(today: date) -> dict[str, int]:
    """Earlier attempts today; zero (fail open) if the API can't be read."""
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        return {}
    try:
        current = int(os.environ.get("GITHUB_RUN_ID", "0")) or None
        base = f"https://api.github.com/repos/{repo}/actions"
        since = datetime.combine(today, datetime.min.time(), CENTRAL).astimezone(timezone.utc)
        runs = _api(
            f"{base}/workflows/{WORKFLOW_FILE}/runs?per_page=30&created="
            + urllib.parse.quote(f">={since:%Y-%m-%dT%H:%M:%SZ}"),
            token,
        ).get("workflow_runs", [])
        jobs = {
            r["id"]: _api(f"{base}/runs/{r['id']}/jobs?per_page=50", token).get("jobs", [])
            for r in runs
            if r.get("id") != current
        }
        return attempts_from_runs(runs, jobs, today, current)
    except Exception as exc:  # noqa: BLE001
        print(f"[daily_guard] Could not read earlier runs ({exc}); counting none.")
        return {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch"))
    parser.add_argument("--log", default="pipeline_log.jsonl")
    parser.add_argument("--only", default="all", help="manual runs: all, finance, tech or luxury")
    args = parser.parse_args(argv)

    now = datetime.now(timezone.utc)
    today = central(now).date()
    log_path = Path(args.log)
    lines = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    posted = posted_today(lines, today)
    attempts = fetch_attempts(today) if args.event == "schedule" else {}
    plan, why = decide(args.event, now, posted, attempts, only=args.only)

    print(f"[daily_guard] {today} Central: {why}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.writelines(f"{c}={'true' if plan[c] else 'false'}\n" for c in CHANNELS)
            fh.write(f"any={'true' if any(plan.values()) else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
