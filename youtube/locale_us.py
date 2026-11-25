"""
youtube/locale_us.py
Keeps every channel aimed at a US audience.

NDCH is a US brand, but the research step and trending topics were pulling in
UK framing (CPIH, pounds, UK energy bills). This module holds:
  - US_AUDIENCE_RULES: one block appended to every script/editor prompt
  - find_non_us_markers(): a last-line check run on the finished script, titles,
    on-screen hook, description, tags and b-roll queries before it ships
"""

from __future__ import annotations

import re
from typing import Any

US_AUDIENCE_RULES = """

AUDIENCE: The viewer lives in the United States. Everything must be American:
- Money in US dollars ($) only. Never pounds (£), euros or "quid".
- US rules, agencies, accounts and data only (IRS, BLS CPI, Fed, FDIC, 401(k), IRA, HSA, \
state rules). Never UK, Australian or Canadian programs (no ISA, HMRC, NHS, Ofgem, CPIH, \
council tax, Bank of England, superannuation, RRSP, TFSA).
- If the research brief is about another country, use the US equivalent or leave it out; \
do not mention the other country.
- American spelling and wording (color, favorite, apartment, gas, checking account).
- B-roll queries must describe US settings (no UK bills, UK streets or British currency)."""

# Terms that only appear when content has drifted to the UK (or AU/CA).
# Brand heritage like "British craftsmanship" is not blocked; money,
# government and regulation framing is.
_PATTERNS = [
    r"£", r"\bGBP\b", r"\bquid\b", r"\bpence\b",
    r"\bU\.?K\.?(?=$|[^A-Za-z])", r"\bUnited Kingdom\b",
    r"\bHMRC\b", r"\bNHS\b", r"\bOfgem\b", r"\bCPIH\b", r"\bISAs?\b",
    r"\bcouncil tax\b", r"\bBank of England\b", r"\bFTSE\b", r"\bstamp duty\b",
    r"\bNational Insurance\b", r"\bsuperannuation\b", r"\bRRSPs?\b", r"\bTFSAs?\b",
]
_RX = re.compile("|".join(_PATTERNS), re.IGNORECASE)
# These are only markers in capitals (lower-case "isa"/"nhs" don't occur, but
# "uk" inside words is excluded by the boundaries above).
_CASE_SENSITIVE = {"isa", "isas"}

CHECKED_FIELDS = ("title_a", "title_b", "on_screen_hook", "description", "script", "tags", "broll_queries")


def _texts(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        out: list[str] = []
        for v in value:
            out.extend(_texts(v))
        return out
    return [str(value)]


def find_non_us_markers(script_data: dict[str, Any] | str) -> list[str]:
    """Return the non-US terms found (empty list = clean)."""
    if isinstance(script_data, str):
        texts = [script_data]
    else:
        texts = []
        for key in CHECKED_FIELDS:
            texts.extend(_texts(script_data.get(key)))
    found: list[str] = []
    for text in texts:
        for m in _RX.finditer(text):
            term = m.group(0)
            if term.lower() in _CASE_SENSITIVE and term != term.upper():
                continue
            if term not in found:
                found.append(term)
    return found
