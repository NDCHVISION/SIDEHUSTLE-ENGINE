"""
youtube/v2/flags.py
Feature-flag matrix. Every V2 behavior is off by default except the ones
explicitly safe to run inert (see DEFAULTS) — flipping main's production
behavior requires an explicit env var, never a code change alone.

See docs/v2/MIGRATION_PLAN.md for the rollout sequence these gate.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

FLAG_NAMES = [
    "V2_TOPIC_ENGINE",
    "V2_EVIDENCE_ENGINE",
    "V2_SCENE_PLANNER",
    "V2_VISUAL_ENGINE",
    "V2_QUALITY_GATE",
    "V2_ANALYTICS",
    "V2_DASHBOARD",
    "HUMAN_APPROVAL_REQUIRED",
    "TWO_UPLOADS_PER_DAY",
    "V2_AI_FOOTAGE",  # not in the mission's original list but required by
                       # VISUAL_ENGINE_SPEC.md to keep Kling/PiAPI off by default
    "AFFILIATE_CTA_ENABLED",  # growth-priority pass: no automatic video may carry an
                               # affiliate CTA or referral link until this is explicitly
                               # flipped on by a human — see docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md
    "CANARY_MODE",  # Phase 11: the only flag that lets youtube/v2/canary.py call the
                     # real YouTube upload API. Off by default — see docs/v2/LIVE_VALIDATION_AND_CANARY.md.
]

# Safe-by-default matrix: every pipeline-altering flag defaults to False
# (main's current behavior is untouched until explicitly enabled).
# HUMAN_APPROVAL_REQUIRED defaults True — the one flag that's "safer on."
# TWO_UPLOADS_PER_DAY defaults False — cadence never increases automatically
# (guardrail #10), and V2_AI_FOOTAGE defaults False — no assumed paid spend
# (confirmed PIAPI_KEY has never been configured, docs/v2/CURRENT_SYSTEM_MAP.md).
DEFAULTS: dict[str, bool] = {
    "V2_TOPIC_ENGINE": False,
    "V2_EVIDENCE_ENGINE": False,
    "V2_SCENE_PLANNER": False,
    "V2_VISUAL_ENGINE": False,
    "V2_QUALITY_GATE": False,
    "V2_ANALYTICS": False,
    "V2_DASHBOARD": False,
    "HUMAN_APPROVAL_REQUIRED": True,
    "TWO_UPLOADS_PER_DAY": False,
    "V2_AI_FOOTAGE": False,
    "AFFILIATE_CTA_ENABLED": False,
    "CANARY_MODE": False,
}

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


class FlagError(ValueError):
    pass


def is_enabled(flag_name: str) -> bool:
    """
    Reads a flag from the environment, falling back to DEFAULTS. Rejects
    unrecognized flag names loudly (a typo'd flag name silently defaulting
    to "off" could hide a real configuration mistake) and rejects
    unparseable values loudly rather than guessing.
    """
    if flag_name not in DEFAULTS:
        raise FlagError(f"Unknown feature flag {flag_name!r} — not in flags.FLAG_NAMES.")

    raw = os.environ.get(flag_name, "").strip().lower()
    if not raw:
        return DEFAULTS[flag_name]
    if raw in _TRUTHY:
        return True
    if raw in _FALSY:
        return False
    raise FlagError(f"Flag {flag_name}={raw!r} is not a recognized boolean value ({_TRUTHY | _FALSY}).")


@dataclass(frozen=True)
class FlagSnapshot:
    values: dict[str, bool]

    def __getitem__(self, flag_name: str) -> bool:
        return self.values[flag_name]


def snapshot() -> FlagSnapshot:
    """A single read of all flags at once — for logging/dashboard display,
    so a run's flag state is captured consistently rather than re-read
    (and potentially changed mid-run) at each call site."""
    return FlagSnapshot(values={name: is_enabled(name) for name in FLAG_NAMES})
