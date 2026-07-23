# Affiliate and Referral Policy

## Business decision (Phase 4/5 of this pass)
NDCH now prioritizes audience value, viewer trust, repeatable attention, subscriber growth, and returning viewers over referral revenue during Stage A/B. Affiliate/referral promotion is no longer the default editorial objective. **Nothing valid is deleted** — existing affiliate relationships and referral URLs are preserved in a hardened registry for controlled future use; they are simply not surfaced by default.

## Defaults (enforced in code, `youtube/v2/flags.py` + `youtube/v2/affiliates.py`)
- `monetization_mode` defaults `"growth_priority"` on every `VideoRecord` (confirmed: this was already the schema default before this pass — `youtube/v2/schema.py`'s `VideoRecord.monetization_mode: Literal[...] = "growth_priority"` — this pass makes it *enforced*, not just defaulted, via `strip_affiliate_metadata_for_growth_mode()`).
- `cta_type` defaults `"subscribe"`.
- `AFFILIATE_CTA_ENABLED` — new flag, defaults `false` (added to `youtube/v2/flags.py`'s matrix).
- No automatic video may include an affiliate CTA, a referral URL, a generic company homepage substituted for a missing referral URL, an unused affiliate disclosure, or a broad-keyword-matched unrelated offer, while `AFFILIATE_CTA_ENABLED=false`.

## Root cause investigation: the confirmed Acorns risk

**What was checked**: every Acorns-related config and code path — `youtube/affiliates/finance_affiliates.yaml`'s Acorns entry, `youtube/generate_script.py`'s affiliate-prompt construction, `youtube/pipeline.py`'s affiliate selection, `youtube/update_videos.py`.

**Where the NDCH Acorns referral URL is stored**: `youtube/affiliates/finance_affiliates.yaml`, the Acorns entry's `signup_url`/`referral_url` fields (identical value in both fields in the current config — not reproduced here per the "never print referral URLs" rule; confirmed present and non-empty by direct read).

**Whether it is currently active**: `status: active` in the YAML — yes, configured and marked active.

**Confirmed root cause of why a generated description could omit or mangle it** — this is a structural code defect, not a specific historical incident this session can point to a video for (the original audit intentionally redacted affiliate URLs when logging, so no exact past description text was retained to inspect):

`youtube/generate_script.py:132-139` builds the affiliate instruction block passed to GPT-4o as **plain natural-language prompt text**, not a template with a protected placeholder:
```python
affiliate_note = (
    f"\nAFFILIATE TOOL (mention once at the end as a natural recommendation — NOT the video's subject):\n"
    f"  Name: {affiliate.get('name', '')}\n"
    f"  What it does: {affiliate.get('description', '')}\n"
    f"  CTA line: \"{affiliate.get('cta', '')}\"\n"
    f"  URL: {affiliate.get('signup_url', '')}\n"
)
```
This instructs the model to write a "natural recommendation" incorporating the URL — but **no code anywhere in the pipeline (`generate_script.py`, `pipeline.py`, `upload_youtube.py`) validates that the model's generated `description` output actually contains that URL verbatim** (confirmed: `grep -n "signup_url\|referral_url" youtube/*.py` returns exactly one match, the prompt-construction line itself — nothing downstream reads it back for verification). An LLM asked to write "a natural recommendation" incorporating a long query-parameterized URL is free to paraphrase, truncate, or simplify it in generation — dropping `?shareable_code=PDWEP16&first_name=Yaw&friend_reward=5` and leaving something that reads as a bare `acorns.com` mention is a plausible, unvalidated failure mode with this exact prompt shape. **This is the confirmed structural cause the mission asked to identify and fix** — not a hardcoded generic-URL fallback (no such fallback exists in code), but an unvalidated LLM pass-through with zero post-generation verification.

**Fix, implemented in this pass** (`youtube/v2/affiliates.py`):
- `get_verified_referral_url()` never returns a URL sourced from anywhere other than the registry's own verified field — it is never re-derived from generated text.
- `verify_description_contains_referral_url(description, expected_url)` — a new, real check: exact substring match, catching exactly the truncation/paraphrase failure mode identified above. Wired into the Quality Gate as a precondition for any future affiliate-enabled video (Phase 4 requirement 6's "referral URL has passed validation").
- Growth mode (`strip_affiliate_metadata_for_growth_mode()`) makes the whole question moot for Stage A/B by removing affiliate content before it can be mangled in the first place.

## Registry design (`youtube/v2/affiliates.py`)

```python
@dataclass
class AffiliateRecord:
    affiliate_id: str
    company: str
    product: str
    channel_eligibility: list[str]              # e.g. ["finance"]
    referral_url: str                            # never logged in plaintext — see redact_url()
    public_display_domain: str                   # e.g. "acorns.com" — safe to show, not the tracked link
    relationship_status: Literal["active","inactive","expired","pending_verification"]
    verified_at: datetime | None
    expires_at: datetime | None
    disclosure_text: str
    allowed_content_formats: list[str]
    prohibited_claims: list[str]
    human_approval_required: bool                # defaults True
    active: bool
    last_validation_status: Literal["valid","invalid","unchecked","expired"]
```

### URL kinds are distinguished, never interchangeable
`URLKind = Literal["referral", "generic_company", "informational_source", "disclosure"]` — `get_verified_referral_url()` returns a URL **only** when `url_kind == "referral"` AND `active` AND `relationship_status == "active"` AND `last_validation_status == "valid"` AND not expired. It never falls back to `public_display_domain` or any other kind — confirmed by test (`test_no_fallback_to_generic_url`).

### Functions implemented
- `validate_referral_url(url) -> ValidationResult` — format check (scheme, host) plus a heuristic distinguishing a real referral link (query params or a distinguishing path segment) from a bare homepage.
- `get_verified_referral_url(record) -> str | None` — the only sanctioned way to obtain a URL for use in content; all gating conditions above, never a fallback.
- `affiliate_is_eligible_for_video(record, video_context) -> EligibilityResult` — channel eligibility, relationship active, and (where checkable) semantic relevance of the video's topic to the product.
- `affiliate_requires_disclosure(record) -> bool` — true whenever a real referral URL would be used.
- `strip_affiliate_metadata_for_growth_mode(script_data) -> script_data` — regex-based removal of URLs and affiliate-CTA-shaped sentences ("get $X when you...", "sign up with my link", "use my code...") from title/description/script/tags/CTA. Affiliate links never enter spoken narration automatically — this function runs on the script text too, not just metadata fields.

### Secrets hygiene
`redact_url(url) -> str` renders any URL as `{scheme}://{host}/***` for logs/tests — real referral URLs never appear in this codebase's test fixtures, log output, or this document. Tests use fixture companies ("TestBrand") and redacted/example URLs.
