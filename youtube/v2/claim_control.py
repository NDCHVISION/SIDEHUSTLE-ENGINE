"""
youtube/v2/claim_control.py
Claim-Control System — NDCH Proof Engine locked-claim-control mission
(2026-07-21).

Replaces blacklist-dependent narration control with structured script
assembly at three risk-appropriate levels. Two prior correction passes on
se_how_banks_make_money each found a new LLM paraphrase evading an
expanding prohibited-phrase pattern list (canonical_evidence.py's
extract_prohibited_claim_hits / extract_direct_transfer_claim_hits) — a
blacklist can only ever cover phrasings someone thought to check for, and
a generative model's paraphrase space is open-ended. This module's premise
is different: for the specific sentences where paraphrasing itself IS the
risk, don't ask the LLM to write them at all.

Three control levels:
  - "free": the LLM writes this field with no constraint beyond normal
    editorial guidance (hooks, transitions, closing lines — low factual
    risk, wording doesn't matter to correctness).
  - "constrained": not yet implemented for any real topic (no current
    topic needs it) — reserved for claims where wording may vary but
    meaning must stay inside an approved semantic boundary, validated
    after generation rather than fixed in advance.
  - "locked": the exact text is used verbatim, every time. The LLM never
    sees these blocks as something to write — only as fixed sentences to
    write natural connective narration AROUND.

The existing regex-based detectors (extract_prohibited_claim_hits,
extract_direct_transfer_claim_hits in canonical_evidence.py) remain in
place as DEFENSE IN DEPTH against the free fields and the final assembled
script — not the primary control. For a locked block, they are
structurally unnecessary (the text is fixed and known-correct by
construction) but still run as a sanity check that assembly didn't corrupt
anything.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Optional

ClaimControlLevel = Literal["free", "constrained", "locked"]


@dataclass
class ClaimBlock:
    block_id: str
    control_level: ClaimControlLevel
    # Required for "locked" — the exact, final text, never rewritten.
    text: Optional[str] = None
    # For "constrained" (reserved, unused by any topic yet): the concepts
    # the generated text must express, in the LLM's own words, but not verbatim.
    required_concepts: list[str] = field(default_factory=list)
    prohibited_interpretations: list[str] = field(default_factory=list)
    allowed_variability: str = ""
    validation_method: str = ""  # "verbatim" | "free" | "semantic" (reserved)
    fallback_text: Optional[str] = None


# NDCH Proof Engine locked-claim-control mission — the banking pilot's own
# four locked blocks, verbatim per mission specification. Wording changes
# here require the same editorial review as any other factual claim; this
# is not a place for stylistic tweaks.
_LOCKED_MECHANISM_TEXT = (
    "Deposits are one source of bank funding. Banks also rely on capital and "
    "other funding, and lending occurs under liquidity, regulatory, and risk constraints."
)
_LOCKED_RATE_STATEMENT_TEXT = (
    "Banks may pay depositors one interest rate while charging borrowers a higher rate."
)
_LOCKED_EXAMPLE_TEXT = (
    "In this simplified example, the difference is about four hundred ninety dollars "
    "in gross interest spread."
)
_LOCKED_QUALIFICATION_TEXT = (
    "That spread is not pure profit. Operating costs and loan losses still reduce it."
)

# Deterministic fallback for the FREE fields — used only if free-field
# generation or validation fails after the retry budget is exhausted (see
# live_generation.py's structured-assembly call site). Never used for
# locked blocks, which have no failure mode to fall back from.
#
# Per-topic, not a single shared dict keyed only by field name — a real
# defect caught before it shipped (NDCH Finance exemplar-promotion
# mission): the original single flat dict's fallback TEXT was factually
# specific to banking ("Your bank may pay you one rate...") despite being
# structured as if any topic's "hook" field could safely reuse it. Once a
# second topic existed, that fallback text would have been silently wrong
# for it (a banking sentence standing in for a credit-card or index-fund
# topic) rather than merely generic-but-safe. brand_close's fallback is
# genuinely shared (identical, correct CTA for every Finance topic).
_SAFE_FALLBACK_FREE_FIELDS_BY_TOPIC: dict[str, dict[str, str]] = {
    "se_how_banks_make_money": {
        "hook": "Your bank may pay you one rate while charging someone else a much higher one.",
        "transition_to_mechanism": "Here's how that actually works.",
        "transition_to_rate": "The rates tell the real story.",
        "transition_to_example": "Here's a simplified example.",
        "implication": "That gap is one of the systems behind banking.",
        "brand_close": "Follow NDCH Finance for the systems behind money and wealth.",
    },
    "se_credit_card_payment_flow": {
        "hook": "A card payment feels instant, but several parties are actually involved.",
        "transition_to_mechanism": "Here's how that actually works.",
        "mechanism_description": "Your payment moves through the merchant's bank, the card network, and your bank before it's approved.",
        "transition_to_settlement": "The timing tells the real story.",
        "implication": "That chain of steps is one of the systems behind everyday payments.",
        "brand_close": "Follow NDCH Finance for the systems behind money and wealth.",
    },
    "se_index_fund_tracking": {
        "hook": "An index fund doesn't try to predict the market — it copies it.",
        "transition_to_mechanism": "Here's how that actually works.",
        "mechanism_description": "The fund buys the same companies as its index, in the same proportions.",
        "transition_to_rebalancing": "The tracking process tells the real story.",
        "implication": "That process is one of the systems behind index investing.",
        "brand_close": "Follow NDCH Finance for the systems behind money and wealth.",
    },
}


def structured_fields_for_topic(topic_id: str) -> Optional[dict]:
    """
    Returns the field structure (ordered field list + per-field ClaimBlock)
    for topics using structured claim-control assembly, or None for every
    other topic — same "never fabricate/never assume" contract as
    counter_spec_for_topic()/flow_diagram_spec_for_topic(). Topics not
    returned here keep using live_generation.py's original single-call,
    free-form generation path completely unchanged.
    """
    if topic_id == "se_how_banks_make_money":
        return {
            "field_order": [
                "hook", "transition_to_mechanism", "locked_mechanism",
                "transition_to_rate", "locked_rate_statement",
                "transition_to_example", "locked_example", "locked_qualification",
                "implication", "brand_close",
            ],
            "blocks": {
                "hook": ClaimBlock("hook", "free", validation_method="free"),
                "transition_to_mechanism": ClaimBlock("transition_to_mechanism", "free", validation_method="free"),
                "locked_mechanism": ClaimBlock(
                    "locked_mechanism", "locked", text=_LOCKED_MECHANISM_TEXT, validation_method="verbatim",
                ),
                "transition_to_rate": ClaimBlock("transition_to_rate", "free", validation_method="free"),
                "locked_rate_statement": ClaimBlock(
                    "locked_rate_statement", "locked", text=_LOCKED_RATE_STATEMENT_TEXT, validation_method="verbatim",
                ),
                "transition_to_example": ClaimBlock("transition_to_example", "free", validation_method="free"),
                "locked_example": ClaimBlock(
                    "locked_example", "locked", text=_LOCKED_EXAMPLE_TEXT, validation_method="verbatim",
                ),
                "locked_qualification": ClaimBlock(
                    "locked_qualification", "locked", text=_LOCKED_QUALIFICATION_TEXT, validation_method="verbatim",
                ),
                "implication": ClaimBlock("implication", "free", validation_method="free"),
                "brand_close": ClaimBlock("brand_close", "free", validation_method="free"),
            },
        }
    if topic_id == "se_credit_card_payment_flow":
        # NDCH Finance exemplar-promotion mission — promotes the design-
        # time claim_control_map.json classification at docs/v2/
        # transformer_validation/se_credit_card_payment_flow/ into the
        # live dispatch table, unchanged from that review: 6 free fields,
        # 3 locked (settlement timing, fee allocation, rate-variability
        # qualifier) — the three claims where a paraphrase could most
        # easily invert who pays or imply a false universal rate.
        return {
            "field_order": [
                "hook", "transition_to_mechanism", "mechanism_description",
                "transition_to_settlement", "locked_settlement_timing",
                "locked_fee_statement", "locked_qualification",
                "implication", "brand_close",
            ],
            "blocks": {
                "hook": ClaimBlock("hook", "free", validation_method="free"),
                "transition_to_mechanism": ClaimBlock("transition_to_mechanism", "free", validation_method="free"),
                "mechanism_description": ClaimBlock("mechanism_description", "free", validation_method="free"),
                "transition_to_settlement": ClaimBlock("transition_to_settlement", "free", validation_method="free"),
                "locked_settlement_timing": ClaimBlock(
                    "locked_settlement_timing", "locked",
                    text=(
                        "Authorization is near instant, but settlement, meaning the funds actually "
                        "reaching the merchant, typically takes one to three business days."
                    ),
                    validation_method="verbatim",
                ),
                "locked_fee_statement": ClaimBlock(
                    "locked_fee_statement", "locked",
                    text="The interchange fee is paid by the merchant, not the cardholder, directly.",
                    validation_method="verbatim",
                ),
                "locked_qualification": ClaimBlock(
                    "locked_qualification", "locked",
                    text="The exact fee rate varies by card network, merchant category, and processor agreement.",
                    validation_method="verbatim",
                ),
                "implication": ClaimBlock("implication", "free", validation_method="free"),
                "brand_close": ClaimBlock("brand_close", "free", validation_method="free"),
            },
        }
    if topic_id == "se_index_fund_tracking":
        # Same promotion rationale as se_credit_card_payment_flow — see
        # docs/v2/transformer_validation/se_index_fund_tracking/
        # claim_control_map.json for the original design-time review.
        # 6 free fields, 2 locked (the no-guarantee statement and the
        # tracking-error qualification) — the two claims where a
        # paraphrase risks implying a promised return or masking that a
        # small tracking gap is expected, not a defect.
        return {
            "field_order": [
                "hook", "transition_to_mechanism", "mechanism_description",
                "transition_to_rebalancing", "locked_no_guarantee_statement",
                "locked_tracking_error_qualification", "implication", "brand_close",
            ],
            "blocks": {
                "hook": ClaimBlock("hook", "free", validation_method="free"),
                "transition_to_mechanism": ClaimBlock("transition_to_mechanism", "free", validation_method="free"),
                "mechanism_description": ClaimBlock("mechanism_description", "free", validation_method="free"),
                "transition_to_rebalancing": ClaimBlock("transition_to_rebalancing", "free", validation_method="free"),
                "locked_no_guarantee_statement": ClaimBlock(
                    "locked_no_guarantee_statement", "locked",
                    text="An index fund does not guarantee it will match its index exactly.",
                    validation_method="verbatim",
                ),
                "locked_tracking_error_qualification": ClaimBlock(
                    "locked_tracking_error_qualification", "locked",
                    text=(
                        "Tracking error, a small gap between the fund's return and the index's "
                        "return, is normal and expected, driven mainly by fees and rebalancing "
                        "timing. Past tracking performance does not guarantee future results."
                    ),
                    validation_method="verbatim",
                ),
                "implication": ClaimBlock("implication", "free", validation_method="free"),
                "brand_close": ClaimBlock("brand_close", "free", validation_method="free"),
            },
        }
    return None


def free_field_ids_for_topic(topic_id: str) -> list[str]:
    """The subset of field_order whose control_level is 'free' — the only
    fields an LLM call is ever asked to write for a structured topic."""
    structured = structured_fields_for_topic(topic_id)
    if structured is None:
        return []
    return [fid for fid in structured["field_order"] if structured["blocks"][fid].control_level == "free"]


def build_structured_generation_prompt(topic_id: str) -> Optional[str]:
    """
    Returns the instruction text asking an LLM to write ONLY the free
    fields, in a fixed labeled format — never the locked blocks, which are
    described to the LLM only as fixed context it must write natural
    connective narration around. Returns None for topics with no
    structured fields (caller falls through to the original prompt path).
    """
    structured = structured_fields_for_topic(topic_id)
    if structured is None:
        return None

    free_ids = free_field_ids_for_topic(topic_id)
    locked_preview = "\n".join(
        f"  - {fid}: \"{structured['blocks'][fid].text}\""
        for fid in structured["field_order"]
        if structured["blocks"][fid].control_level == "locked"
    )
    labels = "\n".join(f"{fid.upper()}: <your text>" for fid in free_ids)

    return (
        "CRITICAL — STRUCTURED ASSEMBLY: This script is assembled from fixed blocks. "
        "The following sentences are ALREADY FINALIZED and will be inserted verbatim, in "
        "this order, around whatever you write. Do NOT write these yourself, do NOT "
        "paraphrase them, do NOT summarize them — treat them only as fixed context your "
        "own text must connect naturally with:\n"
        f"{locked_preview}\n\n"
        "Your job is ONLY to write the short connective/framing text listed below — "
        "nothing else. Each should be a single short line (a hook is 8-15 words; "
        "transitions are 3-8 words; the implication and brand close are one short "
        "sentence each). Do not restate the mechanism, the rates, the arithmetic, or the "
        "profit qualification in your own words — the locked sentences already do that.\n\n"
        "Return your answer in EXACTLY this format, one line per label, nothing else:\n"
        f"{labels}"
    )


_FIELD_LABEL_RE_CACHE: dict[str, re.Pattern] = {}


def parse_structured_free_fields(raw_text: str, field_ids: list[str]) -> dict[str, str]:
    """
    Parses an LLM response in the LABEL: text format requested by
    build_structured_generation_prompt() into {field_id: text}. Missing or
    unparseable fields are simply absent from the returned dict — callers
    apply _SAFE_FALLBACK_FREE_FIELDS for anything missing, never leave a
    field empty in the final assembled script.
    """
    result: dict[str, str] = {}
    for fid in field_ids:
        label = fid.upper()
        pattern = _FIELD_LABEL_RE_CACHE.get(label)
        if pattern is None:
            pattern = re.compile(rf"^{re.escape(label)}:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
            _FIELD_LABEL_RE_CACHE[label] = pattern
        m = pattern.search(raw_text)
        if m:
            result[fid] = m.group(1).strip().strip('"')
    return result


def fill_missing_free_fields_with_fallback(
    free_field_values: dict[str, str], field_ids: list[str], topic_id: str,
) -> dict[str, str]:
    """Returns a copy of free_field_values with any missing/blank field_ids
    filled from the deterministic safe fallback — the mission's required
    'deterministic fallback behavior,' applied per-field rather than
    aborting the whole script. topic_id is required (not optional/
    defaulted) so a topic can never silently borrow another topic's
    factually-specific fallback text — see _SAFE_FALLBACK_FREE_FIELDS_BY_
    TOPIC's docstring for the real defect this prevents."""
    filled = dict(free_field_values)
    topic_fallbacks = _SAFE_FALLBACK_FREE_FIELDS_BY_TOPIC.get(topic_id, {})
    for fid in field_ids:
        if not filled.get(fid, "").strip():
            filled[fid] = topic_fallbacks.get(fid, "")
    return filled


def assemble_structured_script(topic_id: str, free_field_values: dict[str, str]) -> Optional[str]:
    """
    Assembles the final narration for a structured topic: locked blocks
    verbatim, free blocks from free_field_values (already fallback-filled
    by the caller). Returns None if topic_id has no structured fields —
    callers use this as the gate for whether to use this assembly path at
    all.
    """
    structured = structured_fields_for_topic(topic_id)
    if structured is None:
        return None
    parts = []
    for fid in structured["field_order"]:
        block = structured["blocks"][fid]
        if block.control_level == "locked":
            parts.append(block.text)
        else:
            value = free_field_values.get(fid, "").strip()
            if value:
                parts.append(value)
    return " ".join(parts)


def validate_locked_blocks_intact(topic_id: str, assembled_script: str) -> list[str]:
    """
    Structural integrity check: returns the block_ids of any LOCKED block
    whose exact text is missing from assembled_script. Should always be
    empty if assemble_structured_script() was used correctly — this
    exists to catch assembly bugs (e.g. a future refactor accidentally
    truncating or reordering), not to validate content that is already
    guaranteed correct by construction.
    """
    structured = structured_fields_for_topic(topic_id)
    if structured is None:
        return []
    missing = []
    for fid, block in structured["blocks"].items():
        if block.control_level == "locked" and block.text not in assembled_script:
            missing.append(fid)
    return missing
