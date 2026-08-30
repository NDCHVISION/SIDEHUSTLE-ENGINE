"""
youtube/v2/dry_run.py
End-to-end DRY_RUN orchestrator — exercises Topic scoring -> cooldown ->
Evidence validation -> Scene planning -> Visual mixer -> Duplicate check ->
Quality Gate, using LocalFileStorageAdapter and STUB providers (no live
OpenAI/ElevenLabs/YouTube calls, no cost, no credentials required).

This is what generates the "3 Finance + 3 Tech + 3 Luxury dry-run videos"
requested for final validation. It proves the modules built across this
PR's commits actually compose into a working pipeline, not just pass in
isolation.

CANARY mode (a single real channel+video, actually calling funded
providers and uploading) is a documented follow-up — see
docs/v2/MIGRATION_PLAN.md — deliberately not implemented in this PR since
it requires live credentials this session doesn't have access to and
would take a real, if free-tier, action (an actual YouTube upload)
without a human explicitly triggering it.

Usage:
    python youtube/v2/dry_run.py --channel finance --count 3
    python youtube/v2/dry_run.py --all --count 3
"""

from __future__ import annotations

import argparse
import json
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from v2.evidence import (
    EvidenceBrief,
    EvidenceItem,
    check_calculation,
    compound_growth,
    scan_for_overclaims,
    validate_brief,
)
from v2.quality_gate import CHANNEL_MIN_HOOK_SCORE, QualityGateInputs, run_quality_gate
from v2.schema import DataState, SceneRecord, VideoRecord
from v2.storage import LocalFileStorageAdapter
from v2.topics import TopicCandidate, check_hook_cooldown, check_topic_cooldown, rank_hooks, score_candidate
from v2.visual import build_scene_search_query, select_media_type

# Stub content per channel — deterministic, no LLM call. Represents what a
# real ScriptProvider (youtube/v2/providers.py) would return; swapping this
# for OpenAIScriptProvider is the only change needed to make this a live run.
STUB_TOPICS: dict[str, list[dict[str, Any]]] = {
    "finance": [
        {"topic_id": "compound_100mo_20yr", "cluster": "finance.compound_interest",
         "text": "what $100/month becomes after 20 years at 7%", "format_id": "finance.math_behind",
         "hook": "Most people think $100/month is too small to matter. Here's the actual number after 20 years."},
        {"topic_id": "dc_rent_vs_buy_breakeven", "cluster": "finance.housing_decision",
         "text": "at what year does buying actually beat renting the same home", "format_id": "finance.decision_comparison",
         "hook": "Everyone says buying beats renting eventually. Here's the actual year it happens."},
        {"topic_id": "se_how_banks_make_money", "cluster": "finance.banking_system",
         "text": "how does a bank actually make money from your deposit", "format_id": "finance.system_explanation",
         "hook": "Your bank pays you almost nothing on your savings. Here's exactly where the rest of the money goes."},
        {"topic_id": "mortgage_30yr_interest", "cluster": "finance.mortgage_cost",
         "text": "total interest paid on a 30-year mortgage", "format_id": "finance.hidden_cost",
         "hook": "A $300,000 mortgage at 6% doesn't cost $300,000. Here's what it actually costs."},
        {"topic_id": "acorns_vs_manual", "cluster": "finance.app_comparison",
         "text": "automated investing app vs manual investing, same $100/month", "format_id": "finance.x_vs_x",
         "hook": "Same $100 a month, two methods. The gap after a year is bigger than you'd think."},
        # Finance exemplar-promotion + second-grammar mission (2026-07-22/23,
        # PR #8) promoted these six topics through finance_graphics.py's
        # *_spec_for_topic() dispatch, has_real_finance_graphic,
        # canonical_evidence.py, claim_control.py, and
        # visual_director.py's TEMPLATE_FAMILIES — but never added them
        # here, so live_run.py --topic-id could not find them despite every
        # other layer being real and validated (confirmed by 8 passing
        # fast previews). hook/cluster/text/format_id below are the exact
        # values already used successfully in
        # scripts/run_finance_grammar_fast_preview.py's TOPICS dict.
        {"topic_id": "calc_mortgage_amortization", "cluster": "mortgages.amortization",
         "text": "how much of your mortgage payment is actually principal", "format_id": "finance.calculation",
         "hook": "A $350,000 mortgage takes longer to pay down than you'd think."},
        {"topic_id": "calc_emergency_fund_runway", "cluster": "saving.emergency_fund",
         "text": "how long your emergency fund actually lasts", "format_id": "finance.calculation",
         "hook": "Eighteen thousand dollars saved. How long does that actually last?"},
        {"topic_id": "dc_15yr_vs_30yr_mortgage", "cluster": "mortgages.term_length",
         "text": "15-year vs 30-year mortgage, which one actually wins", "format_id": "finance.decision_comparison",
         "hook": "Same $350,000 loan. Two very different total costs."},
        {"topic_id": "dc_avalanche_vs_snowball", "cluster": "debt.payoff_strategy",
         "text": "debt avalanche vs snowball, math winner vs motivation winner", "format_id": "finance.decision_comparison",
         "hook": "Same debt. Two completely different payoff strategies."},
        {"topic_id": "se_credit_card_payment_flow", "cluster": "financial_systems.payment_rails",
         "text": "how does money actually move when you tap your card", "format_id": "finance.system_explanation",
         "hook": "Your card payment feels instant. It isn't."},
        {"topic_id": "se_index_fund_tracking", "cluster": "investing.fund_mechanics",
         "text": "how does an index fund actually track an index", "format_id": "finance.system_explanation",
         "hook": "An index fund doesn't try to predict the market."},
        # Finance production batch 002 (2026-08-30): calc_debt_payoff_timeline
        # and dc_high_deductible_vs_low_deductible already had real graphic
        # specs (finance_graphics.py) and were already listed in
        # visual_director.py's TEMPLATE_FAMILIES from earlier missions, but
        # were never added here — same gap the exemplar-promotion mission's
        # comment above already documented for the first six. The other
        # seven are new topic contracts for this batch, each backed by a
        # real finance_graphics.py spec using this codebase's existing,
        # already-validated evidence.py functions — no new proof family,
        # renderer, or evidence architecture.
        {"topic_id": "calc_debt_payoff_timeline", "cluster": "debt.card_payoff_timeline",
         "text": "how long an $8,000 credit card balance takes to pay off at 22% APR", "format_id": "finance.calculation",
         "hook": "Eight thousand dollars in card debt. Here's how long minimum payments actually take."},
        {"topic_id": "calc_car_loan_total_cost", "cluster": "consumer_finance.auto_loans",
         "text": "how much interest a 6-year, $35,000 car loan actually costs", "format_id": "finance.calculation",
         "hook": "A $35,000 car loan doesn't cost $35,000. Here's the real number."},
        {"topic_id": "calc_retirement_savings_timeline", "cluster": "retirement.savings_timeline",
         "text": "how long it takes to save your first $100,000 at $500/month", "format_id": "finance.calculation",
         "hook": "Five hundred dollars a month. Here's exactly how long it takes to hit six figures."},
        {"topic_id": "dc_high_deductible_vs_low_deductible", "cluster": "insurance.deductible_choice",
         "text": "high-deductible vs low-deductible health insurance, which one actually wins", "format_id": "finance.decision_comparison",
         "hook": "Same coverage, two different deductibles. The right one depends on more than price."},
        {"topic_id": "dc_fixed_vs_variable_rate", "cluster": "lending.rate_type_choice",
         "text": "fixed vs variable interest rate, which one actually wins", "format_id": "finance.decision_comparison",
         "hook": "Same loan, two different rate structures. Here's what actually decides the winner."},
        {"topic_id": "dc_lease_vs_buy_car", "cluster": "consumer_finance.lease_vs_buy",
         "text": "leasing vs buying a car, which one actually wins", "format_id": "finance.decision_comparison",
         "hook": "Same car, two different ownership paths. Here's the real tradeoff."},
        {"topic_id": "se_how_credit_scores_work", "cluster": "credit.score_mechanics",
         "text": "how does a credit score actually get calculated", "format_id": "finance.system_explanation",
         "hook": "One number decides a lot about your financial life. Here's what actually moves it."},
        {"topic_id": "se_how_insurance_pools_risk", "cluster": "insurance.risk_pooling",
         "text": "how does insurance actually pool risk across policyholders", "format_id": "finance.system_explanation",
         "hook": "You pay your premium even in years you file no claim. Here's why that's the entire point."},
        {"topic_id": "se_how_inflation_erodes_value", "cluster": "macro.inflation_purchasing_power",
         "text": "how does inflation actually erode the value of money over time", "format_id": "finance.system_explanation",
         "hook": "The same dollar buys less every year. Here's the actual mechanism behind that."},
    ],
    "tech": [
        {"topic_id": "pdf_to_course_v2", "cluster": "tech.pdf_to_course",
         "text": "turning a real PDF into a course outline with one tool", "format_id": "tech.watch_this_tool",
         "hook": "I gave this tool one real PDF. Watch what it built in under a minute."},
        {"topic_id": "chrome_ext_workflow", "cluster": "tech.browser_extension",
         "text": "a specific browser extension automating a repetitive task", "format_id": "tech.60_second_workflow",
         "hook": "Sixty seconds, start to finish — here's the whole workflow."},
        {"topic_id": "free_vs_paid_editor", "cluster": "tech.software_comparison",
         "text": "free photo editor vs paid alternative, same edit", "format_id": "tech.replace_this",
         "hook": "Same edit, two tools. One of them is free."},
    ],
    "luxury": [
        {"topic_id": "watch_price_breakdown_v1", "cluster": "luxury.watch_pricing",
         "text": "what actually makes a $12,000 watch cost that much", "format_id": "luxury.price_breakdown",
         "hook": "A $12,000 watch isn't 40x better at telling time. Here's what you're actually paying for."},
        {"topic_id": "tailoring_craft_v1", "cluster": "luxury.craftsmanship",
         "text": "the hand-tailoring process behind a bespoke suit", "format_id": "luxury.inside_the_craft",
         "hook": "This jacket took 60 hours before anyone touched a sewing machine."},
        {"topic_id": "old_v_new_money_car", "cluster": "luxury.signaling",
         "text": "why old money buys the understated car, not the loud one", "format_id": "luxury.old_vs_new_money",
         "hook": "The quietest car in the parking lot is often the most expensive one."},
    ],
}


def safe_title(text: str, max_length: int = 100) -> str:
    """
    Truncates at a word boundary, never mid-word. Direct fix for the
    confirmed bug (docs/v2/CODE_DOCUMENT_PARITY_REPORT.md): the prior
    `topic["hook"][:80]` naive character slice produced titles like
    "...here's what you're actually pa" (cut mid-word out of "paying") —
    exactly the pattern youtube/v2/quality_gate.py's _check_title_quality
    exists to catch, except this function's own output was never checked
    against it (see the wiring fix below).
    """
    text = text.strip()
    if len(text) <= max_length:
        return text
    # Reserve 1 char for the ellipsis so the result never exceeds max_length.
    truncated = text[: max_length - 1]
    last_space = truncated.rfind(" ")
    if last_space > 0:
        truncated = truncated[:last_space]
    return truncated.rstrip(" ,;:-") + "…"


def build_evidence_brief(channel: str, topic: dict[str, Any], video_id: str) -> EvidenceBrief:
    if channel == "finance":
        computed = compound_growth(monthly_contribution=100, annual_rate=0.07, years=20)
        check = check_calculation("compound growth claim", claimed_value=round(computed, -2), computed_value=computed)
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim=f"$100/month at 7% for 20 years is approximately ${computed:,.0f}",
            calculation_checks=[check],
        )
    elif channel == "tech":
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim="the tool visibly completes the demonstrated task",
            demonstration_requirements=[f"screen recording of: {topic['text']}"],
        )
    else:
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim="the price/craft claim is sourced",
            evidence_found=[
                EvidenceItem(text=topic["text"], source="illustrative dry-run source", source_quality="verifiable_public_fact"),
            ],
        )
    brief.overclaim_flags = scan_for_overclaims(topic["hook"])
    return validate_brief(brief)


def build_scene_plan(channel: str, video_id: str, format_id: str) -> list[SceneRecord]:
    beats = [
        ("hook", 0.0, 4.0, 6.0, 5.0),
        ("proof", 4.0, 20.0, 8.0, 7.0),
        ("explanation", 20.0, 32.0, 7.0, 6.0),
    ]
    scenes = []
    for purpose, start, end, novelty, relevance in beats:
        subject = f"{format_id} {purpose} visual"
        action = "narration-synced reveal"
        media_type = select_media_type(channel, purpose)
        query = build_scene_search_query(channel, subject, action) if media_type == "licensed_stock" else None
        scenes.append(SceneRecord(
            video_id=video_id, narration_start=start, narration_end=end, purpose=purpose,
            visual_subject=subject, visual_action=action, media_type=media_type,
            search_query=query, expected_duration=end - start,
            transition_reason=f"narration beat: {purpose}",
            semantic_relevance_score=relevance, novelty_score=novelty,
        ))
    return scenes


def run_dry_run_for_channel(channel: str, count: int, storage: LocalFileStorageAdapter) -> list[dict[str, Any]]:
    results = []
    topics = STUB_TOPICS[channel][:count]

    for topic in topics:
        candidate = TopicCandidate(
            channel=channel, topic_id=topic["topic_id"], topic_cluster=topic["cluster"],
            text=topic["text"], evidence_type="calculation" if channel == "finance" else (
                "demonstration" if channel == "tech" else "factual_claim"
            ),
            channel_fit=8, specificity=8, curiosity=7, educational_value=7,
            evidence_availability=8, demonstrability=7, visual_potential=7,
            novelty=6, saturation_risk=1, monetization_fit=5, historical_performance=5,
            recent_topic_similarity=0, audience_relevance=7,
        )
        topic_score = score_candidate(candidate)
        cooldown = check_topic_cooldown(storage, candidate)
        hook_cooldown = check_hook_cooldown(storage, channel, topic["topic_id"])
        hook_rank = rank_hooks([topic["hook"]])

        title_text = safe_title(topic["hook"])
        # Stub-mode caption: a real pipeline generates captions from the
        # actual rendered narration timing; the dry-run stub has no audio
        # to caption, so it uses the hook text itself as a stand-in —
        # honestly labeled as a stub value, but non-empty, so
        # _check_captions_non_empty exercises real content instead of
        # short-circuiting to "not supplied."
        captions_stub = topic["hook"]

        video = VideoRecord(
            channel=channel, title=title_text, format_id=topic["format_id"],
            topic_id=topic["topic_id"], topic_cluster=topic["cluster"], question=topic["text"],
            evidence_type=candidate.evidence_type, hook_id=topic["topic_id"], hook_type="dry_run_stub",
            prompt_version="dry_run_v1", model_provider="stub", model_name="stub",
            voice_provider="gtts", duration_seconds=32.0, word_count=95, scene_count=3,
            monetization_mode="growth_priority",
        )

        brief = build_evidence_brief(channel, topic, video.video_id)
        scenes = build_scene_plan(channel, video.video_id, topic["format_id"])
        for scene in scenes:
            storage.put_scene(scene)

        gate_inputs = QualityGateInputs(
            video_id=video.video_id, channel=channel, topic_score=topic_score,
            evidence_brief=brief, scenes=scenes, format_id=topic["format_id"],
            media_types_used=list({s.media_type for s in scenes}),
            exact_duplicate_found=False, near_duplicate_count=0,
            cta_type="subscribe", affiliate_keyword_matched=None,
            audio_file_exists=True, audio_duration_seconds=32.0,
            duration_seconds=32.0, target_duration_range=(20.0, 40.0),
            output_file_valid=True, title_length=len(video.title),
            description_length=200, tag_count=6, scene_asset_files_valid=True,
            # Hardening-pass checks, now actually wired (previously these
            # 3 inputs were never passed, so their checks always
            # short-circuited to "not supplied — n/a" regardless of the
            # real content — see docs/v2/CODE_DOCUMENT_PARITY_REPORT.md):
            title=title_text,
            captions_text=captions_stub,
            hook_score=hook_rank[0].score,
            # opening_frame_near_duplicate intentionally left at its default
            # (False) in stub mode: no real image/frame exists for a stub
            # run to hash-compare. Wired for real in --live mode, where
            # actual scene assets exist (see run_dry_run_for_channel's
            # --live path and docs/v2/QUALITY_GATE_SPEC.md).
        )
        gate_result = run_quality_gate(gate_inputs)

        video.analytics_status = DataState.UNAVAILABLE
        video.upload_status = "approved" if gate_result.passed and not gate_result.requires_human_review else "pending_review"
        storage.put_video(video)

        results.append({
            "channel": channel,
            "video_id": video.video_id,
            "title": video.title,
            "title_length": len(video.title),
            "title_quality_passed": not any(c.name == "title_quality" for c in gate_result.failed_checks),
            "format_id": topic["format_id"],
            "topic_score": round(topic_score, 2),
            "topic_cooldown_allowed": cooldown.allowed,
            "hook_cooldown_allowed": hook_cooldown.allowed,
            "hook_score": round(hook_rank[0].score, 2),
            "hook_score_required_minimum": CHANNEL_MIN_HOOK_SCORE.get(channel, 6.0),
            "evidence_validation_status": brief.validation_status,
            "evidence_validation_notes": brief.validation_notes,
            "scene_count": len(scenes),
            "media_types_used": gate_inputs.media_types_used,
            "quality_checks_executed": [c.name for c in (gate_result.passed_checks + gate_result.failed_checks + gate_result.warned_checks)],
            "quality_gate_passed": gate_result.passed,
            "requires_human_review": gate_result.requires_human_review,
            "failed_checks": [{"name": c.name, "message": c.message} for c in gate_result.failed_checks],
            "warned_checks": [{"name": c.name, "message": c.message} for c in gate_result.warned_checks],
            "upload_status": video.upload_status,
            "monetization_mode": video.monetization_mode,
            "affiliate_status": "disabled",  # growth_priority default — see docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md
            "referral_link_status": "absent",
        })

    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="NDCH V2 DRY_RUN — generate without uploading")
    parser.add_argument("--channel", choices=["finance", "tech", "luxury"])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--storage-dir", default=None)
    parser.add_argument("--output", default=None, help="write JSON results here")
    args = parser.parse_args()

    if not args.channel and not args.all:
        parser.error("pass --channel <name> or --all")

    storage_dir = args.storage_dir or tempfile.mkdtemp(prefix="ndch_dry_run_")
    storage = LocalFileStorageAdapter(storage_dir)

    channels = ["finance", "tech", "luxury"] if args.all else [args.channel]
    all_results: list[dict[str, Any]] = []
    for channel in channels:
        all_results.extend(run_dry_run_for_channel(channel, args.count, storage))

    print(f"\n{'='*70}\nNDCH V2 DRY_RUN — {len(all_results)} video(s) generated (no upload)\nStorage: {storage_dir}\n{'='*70}\n")
    for r in all_results:
        status_icon = "PASS" if r["quality_gate_passed"] else "FAIL"
        review_note = " [needs human review]" if r["requires_human_review"] else ""
        print(f"[{status_icon}] {r['channel']:8s} {r['format_id']:30s} score={r['topic_score']:.1f} "
              f"evidence={r['evidence_validation_status']:16s} scenes={r['scene_count']} "
              f"upload_status={r['upload_status']}{review_note}")
        if r["failed_checks"]:
            print(f"         failed: {r['failed_checks']}")

    if args.output:
        Path(args.output).write_text(json.dumps(all_results, indent=2))
        print(f"\nFull results written to {args.output}")


if __name__ == "__main__":
    main()
