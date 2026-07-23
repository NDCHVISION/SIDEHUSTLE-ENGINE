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
            "A $350,000 mortgage doesn't shrink evenly. Early payments go mostly to interest, "
            "not principal. Watch the balance over thirty years at a six and a half percent rate. "
            "After three years, you've barely dented it. It takes time before the curve really "
            "bends down. That's how amortization actually works. Follow NDCH Finance for the "
            "systems behind money and wealth."
        ),
    },
    "calc_emergency_fund_runway": {
        "topic": {
            "topic_id": "calc_emergency_fund_runway", "cluster": "saving.emergency_fund",
            "text": "how long your emergency fund actually lasts", "format_id": "finance.calculation",
            "hook": "Eighteen thousand dollars saved. How long does that actually last?",
        },
        "script": (
            "Eighteen thousand dollars saved, thirty six hundred a month in essential expenses. "
            "Watch the balance drain from month to month. It runs out at exactly five months. "
            "That's your real runway, not a guess. Follow NDCH Finance for the systems behind "
            "money and wealth."
        ),
    },
    "calc_debt_payoff_timeline": {
        "topic": {
            "topic_id": "calc_debt_payoff_timeline", "cluster": "debt.payoff_mechanics",
            "text": "how long a real credit card balance takes to pay off", "format_id": "finance.calculation",
            "hook": "An eight thousand dollar card balance at twenty two percent APR.",
        },
        "script": (
            "Eight thousand dollars on a card at twenty two percent APR. Watch the balance over "
            "three years of steady payments. It takes the full term to reach zero. That's the "
            "real cost of carrying a balance at a high rate. Follow NDCH Finance for the systems "
            "behind money and wealth."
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
