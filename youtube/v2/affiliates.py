"""
youtube/v2/affiliates.py
Affiliate/referral registry, hardened for growth-priority monetization.

Design rules (see docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md):
  - Nothing valid is deleted. This module is additive — it wraps and
    validates the existing youtube/affiliates/*.yaml configs, it does not
    replace them.
  - A referral URL, a generic company URL, an informational-source URL,
    and a disclosure URL are different, non-interchangeable things.
    get_verified_referral_url() only ever returns the first kind, and only
    when every eligibility condition holds — it never falls back to any
    other URL kind (this is the direct fix for the confirmed root cause:
    generate_script.py passes a referral URL into an LLM prompt as free
    text with no downstream verification the model's output preserved it
    verbatim — see AFFILIATE_AND_REFERRAL_POLICY.md's "confirmed Acorns
    risk" section).
  - Real referral URLs are never logged or printed in plaintext by this
    module — see redact_url(). Tests must use fixture/example URLs only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal, Optional
from urllib.parse import urlparse

URLKind = Literal["referral", "generic_company", "informational_source", "disclosure"]
RelationshipStatus = Literal["active", "inactive", "expired", "pending_verification"]
ValidationStatus = Literal["valid", "invalid", "unchecked", "expired"]


class AffiliateError(ValueError):
    pass


@dataclass
class AffiliateRecord:
    affiliate_id: str
    company: str
    product: str
    channel_eligibility: list[str]
    referral_url: str
    url_kind: URLKind = "referral"
    public_display_domain: str = ""
    relationship_status: RelationshipStatus = "pending_verification"
    verified_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    disclosure_text: str = ""
    allowed_content_formats: list[str] = field(default_factory=list)
    prohibited_claims: list[str] = field(default_factory=list)
    human_approval_required: bool = True
    active: bool = False
    last_validation_status: ValidationStatus = "unchecked"


@dataclass
class ValidationResult:
    valid: bool
    reason: str


@dataclass
class EligibilityResult:
    eligible: bool
    reason: str


def redact_url(url: str) -> str:
    """Renders a URL safe for logs/reports/tests: scheme+host only, no
    path/query (which is where referral codes live)."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return "***"
    if not parsed.scheme or not parsed.netloc:
        return "***"
    return f"{parsed.scheme}://{parsed.netloc}/***"


# A bare homepage ("https://acorns.com" or "https://acorns.com/") has no
# query string and no path segment beyond a trailing slash — a real
# referral link carries a tracking code somewhere.
def _looks_like_bare_homepage(parsed) -> bool:
    path = parsed.path.rstrip("/")
    return not path and not parsed.query


def validate_referral_url(url: str) -> ValidationResult:
    """Format + shape validation only — does not check liveness (no network
    calls here). A referral URL must be well-formed AND must not look like
    a bare company homepage, since a homepage is a generic_company URL,
    not a referral URL, and the two must never be used interchangeably."""
    if not url or not url.strip():
        return ValidationResult(False, "URL is empty")
    try:
        parsed = urlparse(url)
    except ValueError as exc:
        return ValidationResult(False, f"URL could not be parsed: {exc}")
    if parsed.scheme not in ("http", "https"):
        return ValidationResult(False, f"URL scheme {parsed.scheme!r} is not http/https")
    if not parsed.netloc:
        return ValidationResult(False, "URL has no host")
    if _looks_like_bare_homepage(parsed):
        return ValidationResult(
            False,
            "URL has no path or query — this looks like a generic company homepage, "
            "not a referral link. A generic homepage must never be used as a referral URL.",
        )
    return ValidationResult(True, "URL is well-formed and carries a distinguishing path/query")


def verify_description_contains_referral_url(description: str, expected_url: str) -> ValidationResult:
    """Catches the confirmed risk: an LLM asked to write natural prose
    around a referral URL may paraphrase or truncate it. This is an exact
    substring check — no fuzzy matching, no normalization beyond
    whitespace-stripping — because a paraphrased or truncated URL is
    exactly the failure this exists to catch, not a false positive to
    smooth over."""
    if not expected_url or not expected_url.strip():
        return ValidationResult(False, "expected_url is empty — nothing to verify against")
    if expected_url.strip() in (description or ""):
        return ValidationResult(True, "description contains the referral URL verbatim")
    return ValidationResult(
        False,
        "description does NOT contain the referral URL verbatim — the generation step "
        "likely paraphrased, truncated, or dropped it. Do not publish.",
    )


def _is_expired(record: AffiliateRecord, now: Optional[datetime] = None) -> bool:
    if record.expires_at is None:
        return False
    now = now or datetime.now(timezone.utc)
    return record.expires_at <= now


def get_verified_referral_url(record: AffiliateRecord, now: Optional[datetime] = None) -> Optional[str]:
    """The only sanctioned way to obtain a URL for use in generated content.
    Returns None (never a substitute URL of any other kind) unless every
    condition holds. This function is the direct fix for guardrail #7:
    'never substitute a generic homepage URL when a referral URL is
    missing/invalid/expired' — there is no fallback branch here at all."""
    if record.url_kind != "referral":
        return None
    if not record.active:
        return None
    if record.relationship_status != "active":
        return None
    if record.last_validation_status != "valid":
        return None
    if _is_expired(record, now):
        return None
    format_check = validate_referral_url(record.referral_url)
    if not format_check.valid:
        return None
    return record.referral_url


def affiliate_is_eligible_for_video(
    record: AffiliateRecord,
    channel: str,
    video_topic_keywords: Optional[list[str]] = None,
) -> EligibilityResult:
    """Channel eligibility + relationship state + (when a topic is supplied)
    a basic relevance check. This is deliberately conservative: it can say
    "not eligible", it never invents relevance to justify use."""
    if channel not in record.channel_eligibility:
        return EligibilityResult(False, f"{record.company} is not configured for channel={channel!r}")
    if not record.active or record.relationship_status != "active":
        return EligibilityResult(False, f"{record.company} relationship is not active")
    if _is_expired(record):
        return EligibilityResult(False, f"{record.company} relationship has expired")
    if video_topic_keywords is not None:
        haystack = " ".join(video_topic_keywords).lower()
        needles = [record.company.lower(), record.product.lower()]
        if not any(needle in haystack for needle in needles if needle):
            return EligibilityResult(
                False,
                f"{record.company}/{record.product} is not central to this video's topic "
                "keywords — an affiliate CTA must not ride along on an unrelated video "
                "(no broad keyword matching to an unrelated offer).",
            )
    return EligibilityResult(True, f"{record.company} is eligible for channel={channel!r}")


def affiliate_requires_disclosure(record: AffiliateRecord) -> bool:
    """True whenever a real referral URL would actually be used. A
    disclosure is never shown when no affiliate relationship is in play
    (guardrail: no disclosure for a relationship that isn't being used)."""
    return record.url_kind == "referral" and bool(record.referral_url)


_AFFILIATE_CTA_PATTERNS = [
    re.compile(r"(?i)use\s+my\s+(code|link)"),
    re.compile(r"(?i)sign\s+up\s+with\s+my\s+link"),
    re.compile(r"(?i)get\s+\$?\d+\s+when\s+you"),
    re.compile(r"(?i)link\s+in\s+(the\s+)?(bio|description)"),
    re.compile(r"(?i)use\s+code\s+\w+"),
    re.compile(r"(?i)affiliate\s+(link|disclosure)"),
]

_URL_PATTERN = re.compile(r"https?://\S+")


def strip_affiliate_metadata_for_growth_mode(script_data: dict) -> dict:
    """Removes URLs and affiliate-CTA-shaped sentences from every text
    field of a script/metadata dict. Runs on the script/narration text
    itself, not just title/description/tags — an affiliate link must not
    enter spoken narration by accident either. Non-destructive to the
    input: returns a new dict, original config records are untouched
    (nothing valid is deleted from the registry, only stripped from this
    one generated artifact)."""
    result = dict(script_data)
    text_fields = ["title", "description", "script", "cta", "hook"]
    for field_name in text_fields:
        value = result.get(field_name)
        if not isinstance(value, str):
            continue
        value = _URL_PATTERN.sub("", value)
        sentences = re.split(r"(?<=[.!?])\s+", value)
        kept = [s for s in sentences if not any(p.search(s) for p in _AFFILIATE_CTA_PATTERNS)]
        result[field_name] = " ".join(s.strip() for s in kept if s.strip()).strip()
    if "tags" in result and isinstance(result["tags"], list):
        result["tags"] = [t for t in result["tags"] if "affiliate" not in t.lower() and "referral" not in t.lower()]
    result["affiliate_id"] = None
    result["cta_type"] = "subscribe" if result.get("cta_type") not in (None, "none") else result.get("cta_type")
    result["monetization_mode"] = "growth_priority"
    return result
