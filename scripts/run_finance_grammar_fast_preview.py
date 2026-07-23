"""
scripts/run_finance_grammar_fast_preview.py
NDCH Finance exemplar-promotion mission — generic fast-preview runner for
any Finance topic (Calculation, Decision Comparison, or System
Explanation), reusing scripts/run_fast_lowres_preview.py's core function
(run_fast_lowres_preview) rather than duplicating it. That function was
already built generically in the capability-audit mission (parameterized
by topic dict + script provider), so this script only adds a plain
(non-claim-controlled) fake script provider for topics outside System
Explanation's locked-claim-control path, and a small per-topic narration
map so every preview's narration is topic-accurate rather than generic
filler.

Runs the REAL generate_live_video() pipeline end to end (real
scene-aware compositor, real graphics rendering incl. the new
render_curve_threshold_clip/render_condition_map_clip grammars, real free
gTTS voice) with fake/free script and footage providers — zero cost.

Run: PYTHONIOENCODING=utf-8 PYTHONPATH=youtube python scripts/run_finance_grammar_fast_preview.py <topic_id>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
from v2.providers import GenerationLog, ScriptResult  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from run_fast_lowres_preview import run_fast_lowres_preview  # noqa: E402

OUT_ROOT = Path(__file__).parent.parent / "docs" / "v2" / "finance_production" / "fast_previews"

# Plain narration per topic — factually accurate to each topic's real
# computed numbers (see the relevant *_spec_for_topic() function in
# youtube/v2/finance_graphics.py), written directly rather than through
# an LLM call, since these providers are zero-cost fakes.
TOPICS: dict[str, dict] = {
    "calc_mortgage_amortization": {
        "topic": {
            "topic_id": "calc_mortgage_amortization", "cluster": "mortgages.amortization",
            "text": "how much of your mortgage payment is actually principal", "format_id": "finance.calculation",
            "hook": "A $350,000 mortgage takes longer to pay down than you'd think.",
        },
        "script": (
            "In this illustrative example, a $350,000 mortgage doesn't shrink evenly. Early "
            "payments go mostly to interest, not principal. Watch the balance over thirty years "
            "at a six and a half percent rate. After three years, you've barely dented it. It "
            "takes time before the curve really bends down. Results depend on the stated "
            "illustrative assumptions. Follow NDCH Finance for the systems behind money and "
            "wealth."
        ),
    },
    "calc_emergency_fund_runway": {
        "topic": {
            "topic_id": "calc_emergency_fund_runway", "cluster": "saving.emergency_fund",
            "text": "how long your emergency fund actually lasts", "format_id": "finance.calculation",
            "hook": "Eighteen thousand dollars saved. How long does that actually last?",
        },
        "script": (
            "In this illustrative example, eighteen thousand dollars saved against thirty six "
            "hundred a month in essential expenses. Watch the balance drain from month to month. "
            "It runs out at exactly five months. Results depend on the stated illustrative "
            "assumptions. Follow NDCH Finance for the systems behind money and wealth."
        ),
    },
    "calc_debt_payoff_timeline": {
        "topic": {
            "topic_id": "calc_debt_payoff_timeline", "cluster": "debt.payoff_mechanics",
            "text": "how long a real credit card balance takes to pay off", "format_id": "finance.calculation",
            "hook": "An eight thousand dollar card balance at twenty two percent APR.",
        },
        "script": (
            "In this illustrative example, eight thousand dollars on a card at twenty two "
            "percent APR. Watch the balance over three years of steady payments. It takes the "
            "full term to reach zero. Results depend on the stated illustrative assumptions. "
            "Follow NDCH Finance for the systems behind money and wealth."
        ),
    },
    "dc_15yr_vs_30yr_mortgage": {
        "topic": {
            "topic_id": "dc_15yr_vs_30yr_mortgage", "cluster": "mortgages.term_length",
            "text": "15-year vs 30-year mortgage, which one actually wins", "format_id": "finance.decision_comparison",
            "hook": "Same $350,000 loan. Two very different total costs.",
        },
        "script": (
            "A 15-year and a 30-year mortgage on the same loan amount. If you can afford the "
            "higher payment, the 15-year saves real money in interest. If you need more monthly "
            "flexibility, the 30-year keeps more cash on hand. The right choice depends on "
            "individual circumstances, not a universal answer. Follow NDCH Finance for the "
            "systems behind money and wealth."
        ),
    },
    "dc_avalanche_vs_snowball": {
        "topic": {
            "topic_id": "dc_avalanche_vs_snowball", "cluster": "debt.payoff_strategy",
            "text": "debt avalanche vs snowball, math winner vs motivation winner", "format_id": "finance.decision_comparison",
            "hook": "Same debt. Two completely different payoff strategies.",
        },
        "script": (
            "Avalanche pays off the highest interest rate first. Snowball pays off the smallest "
            "balance first. Avalanche saves more money mathematically. Snowball gives you early "
            "wins that keep you motivated. The right choice depends on individual circumstances, "
            "not a universal answer. Follow NDCH Finance for the systems behind money and wealth."
        ),
    },
    "dc_high_deductible_vs_low_deductible": {
        "topic": {
            "topic_id": "dc_high_deductible_vs_low_deductible", "cluster": "insurance.plan_choice",
            "text": "high deductible vs low deductible, the real breakeven math", "format_id": "finance.decision_comparison",
            "hook": "Lower premium now, or lower risk later.",
        },
        "script": (
            "A high deductible plan and a low deductible plan trade off differently. If you "
            "rarely file claims, the high deductible plan usually costs less overall. If you "
            "expect a large claim, or can't absorb a large out-of-pocket cost, the low "
            "deductible plan protects you better. The right choice depends on individual "
            "circumstances, not a universal answer. Follow NDCH Finance for the systems behind "
            "money and wealth."
        ),
    },
    "se_credit_card_payment_flow": {
        "topic": {
            "topic_id": "se_credit_card_payment_flow", "cluster": "financial_systems.payment_rails",
            "text": "how does money actually move when you tap your card", "format_id": "finance.system_explanation",
            "hook": "Your card payment feels instant. It isn't.",
        },
        "script": (
            "Your card payment feels instant. It isn't. Here's how that actually works. Your "
            "payment moves through the merchant's bank, the card network, and your bank before "
            "it's approved. The timing tells the real story. Authorization is near instant, but "
            "settlement, meaning the funds actually reaching the merchant, typically takes one to "
            "three business days. The interchange fee is paid by the merchant, not the cardholder, "
            "directly. The exact fee rate varies by card network, merchant category, and processor "
            "agreement. That chain of steps is one of the systems behind everyday payments. Follow "
            "NDCH Finance for the systems behind money and wealth."
        ),
    },
    "se_index_fund_tracking": {
        "topic": {
            "topic_id": "se_index_fund_tracking", "cluster": "investing.fund_mechanics",
            "text": "how does an index fund actually track an index", "format_id": "finance.system_explanation",
            "hook": "An index fund doesn't try to predict the market.",
        },
        "script": (
            "An index fund doesn't try to predict the market, it copies it. Here's how that "
            "actually works. The fund buys the same companies as its index, in the same "
            "proportions. The tracking process tells the real story. An index fund does not "
            "guarantee it will match its index exactly. Tracking error, a small gap between the "
            "fund's return and the index's return, is normal and expected, driven mainly by fees "
            "and rebalancing timing. Past tracking performance does not guarantee future results. "
            "That process is one of the systems behind index investing. Follow NDCH Finance for "
            "the systems behind money and wealth."
        ),
    },
}


class _PlainFakeScriptProvider:
    def __init__(self, script_text: str):
        self._script_text = script_text

    def generate_script(self, prompt):
        return ScriptResult(
            title_a="Preview title A", title_b="Preview title B",
            description="Preview description. #finance", script=self._script_text,
            tags=["finance", "preview"], word_count=len(self._script_text.split()),
            log=GenerationLog(
                provider="fake_preview", model="fake_preview", prompt_version="preview",
                temperature=None, retry_count=0, latency_seconds=0.01, cost_usd=0.0, succeeded=True,
            ),
        )


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TOPICS:
        print(f"Usage: run_finance_grammar_fast_preview.py <{'|'.join(TOPICS)}>", file=sys.stderr)
        sys.exit(1)
    topic_id = sys.argv[1]
    entry = TOPICS[topic_id]
    out_dir = OUT_ROOT / topic_id
    report = run_fast_lowres_preview(
        entry["topic"], _PlainFakeScriptProvider(entry["script"]), out_dir,
    )
    report_path = OUT_ROOT / f"{topic_id}_fast_preview_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
