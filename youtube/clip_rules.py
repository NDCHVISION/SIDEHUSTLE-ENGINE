"""Clips that don't belong under a line, caught in code instead of by eye.

Gemini's Dec 30, 2026 review marked two long videos down hardest for these: moving boxes under
"Transfer or Reset", a calculator under a PDF, a fence under "without access", a rotary phone in a
modern hotel, daylight under a night scene. A stock clip's page name says what is in it, so both
the searches a script asks for and every clip the libraries offer are checked against the words
being spoken. Something the narration really talks about is always allowed.
"""
from __future__ import annotations

import re
from typing import Any, Callable

# what gives it away in a search or clip name -> what the narration must say for it to belong
STAND_INS = [
    (r"cardboard|moving box\w*|packing box\w*|box packing|phone in box|taping .*box", r"\bbox|packag|\bpack|\bmov(e|ing) (house|home|out)|shipping|\bmail"),
    (r"calculator", r"calculat|\badd up\b|\bmath\b"),
    (r"\bfences?\b|chain ?link|prison|jail|\bcage\b|handcuff\w*", r"fence|prison|jail|cage|arrest|handcuff"),
    (r"puzzle|chess|\bmaze\b|domino\w*|tug of war|piggy bank", r"puzzle|chess|maze|domino|piggy"),
    (r"typewriter|rotary|\bdial phone|vintage|retro|antique|payphone|cassette",
     r"typewriter|rotary|vintage|retro|antique|century|decades|\b1[89]\d\d\b|\bheirloom"),
]
NIGHT = r"\bat night\b|\bafter dark\b|\bmidnight\b|\btonight\b|\bnighttime\b|\blate night\b"
DAYLIGHT = r"\bsunny\b|\bsunlit\b|\bsunlight\b|\bdaytime\b|\bsunrise\b|\bsunset\b|\bblue sky\b|\bmorning\b"
DAYLIGHT_SAID = r"\bsun\w*|\bmorning\b|\bdawn\b|\bdaylight\b|\bnoon\b|\bafternoon\b"


def mismatch(name: str, narration: str) -> str | None:
    """Why a search or clip name doesn't belong under this narration, or None."""
    name, said = re.sub(r"[-_/]+", " ", name.lower()), narration.lower()
    for giveaway, needs in STAND_INS:
        if (hit := re.search(giveaway, name)) and not re.search(needs, said):
            return f"stand-in ({hit.group(0)})"
    if (hit := re.search(DAYLIGHT, name)) and re.search(NIGHT, said) and not re.search(DAYLIGHT_SAID, said):
        return f"daylight in a night scene ({hit.group(0)})"
    return None


def searches(queries: list[str], narration: str) -> list[str]:
    """The section's footage searches without the ones that can only bring back a wrong picture."""
    kept = [q for q in queries if not mismatch(q, narration)]
    if len(kept) < len(queries):
        print(f"[clip_rules] Searches left out: {[q for q in queries if q not in kept]}")
    return kept


def clip_check(narration: str) -> Callable[[dict[str, Any]], str | None]:
    """The `accept` check for fetch_footage: judges each clip by its own page name and tags."""
    def check(clip: dict[str, Any]) -> str | None:
        slug = str(clip.get("page_url", "")).rstrip("/").rsplit("/", 1)[-1]
        return mismatch(f"{slug} {clip.get('tags', '')}", narration)
    return check
