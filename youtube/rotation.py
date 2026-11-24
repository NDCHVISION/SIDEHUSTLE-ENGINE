"""
youtube/rotation.py
Which YouTube channel a niche's Short is uploaded to on a given day.

See youtube/experiment.yaml. With the default order [finance, tech, luxury]:

    day 0: finance->finance  tech->tech     luxury->luxury
    day 1: finance->tech     tech->luxury   luxury->finance
    day 2: finance->luxury   tech->finance  luxury->tech
    (repeats)

Anything unreadable falls back to the niche's own channel, so a config typo
can never send a video to an unexpected place.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

EXPERIMENT_PATH = Path(__file__).parent / "experiment.yaml"


def load_experiment(path: Path = EXPERIMENT_PATH) -> dict[str, Any]:
    try:
        import yaml
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return {}


def experiment_day(today: date, cfg: dict[str, Any]) -> int | None:
    """0-based day of the experiment, or None outside the window / when disabled."""
    if not cfg.get("enabled"):
        return None
    try:
        start = date.fromisoformat(str(cfg["start_date"]))
        days = int(cfg.get("days", 15))
    except (KeyError, TypeError, ValueError):
        return None
    offset = (today - start).days
    return offset if 0 <= offset < days else None


def local_today() -> date:
    """The experiment's calendar day in Central time (the channels' home time zone),
    so a run GitHub starts late in the evening still counts for that day."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Chicago")).date()
    except Exception:  # noqa: BLE001  (no tz database: fall back to UTC)
        return datetime.now(timezone.utc).date()


def upload_channel_for(niche: str, today: date | None = None, cfg: dict[str, Any] | None = None) -> str:
    """The channel this niche's Short goes to today."""
    cfg = load_experiment() if cfg is None else cfg
    today = today or local_today()
    day = experiment_day(today, cfg)
    order = [str(c).lower() for c in (cfg.get("order") or [])]
    if day is None or niche not in order or len(set(order)) != len(order):
        return niche
    return order[(order.index(niche) + day) % len(order)]
