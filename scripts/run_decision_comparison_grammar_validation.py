"""
scripts/run_decision_comparison_grammar_validation.py
NDCH Finance exemplar-promotion mission — validates the new
decision_comparison_condition_map_v1 grammar against 3 real topics: the
two required exemplars (dc_15yr_vs_30yr_mortgage, dc_avalanche_vs_
snowball) plus one additional audited topic
(dc_high_deductible_vs_low_deductible).

Condition/winner/conclusion content mirrors youtube/v2/finance_graphics.py's
_CONDITION_MAP_SPECS exactly (the same real editorial judgments the live
pipeline uses) — not independently invented content.

Run: PYTHONPATH=youtube python scripts/run_decision_comparison_grammar_validation.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
from v2.finance_graphics import _CONDITION_MAP_SPECS  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import run_family_storyboard as rfs  # noqa: E402

OUT_ROOT = Path(__file__).parent.parent / "docs" / "v2" / "finance_production" / "decision_comparison_grammar_validation"
BRAND_CLOSE = {"text": "NDCH Finance", "subtext": "the systems behind money and wealth"}

HOOKS = {
    "dc_15yr_vs_30yr_mortgage": ["15-YEAR OR 30-YEAR", "THE ANSWER DEPENDS ON YOUR SITUATION"],
    "dc_avalanche_vs_snowball": ["AVALANCHE OR SNOWBALL", "THE ANSWER DEPENDS ON YOUR SITUATION"],
    "dc_high_deductible_vs_low_deductible": ["HIGH DEDUCTIBLE OR LOW", "THE ANSWER DEPENDS ON YOUR SITUATION"],
}


def build_contracts() -> list[dict]:
    contracts = []
    for topic_id in ["dc_15yr_vs_30yr_mortgage", "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible"]:
        spec = _CONDITION_MAP_SPECS[topic_id]
        contracts.append({
            "topic_id": topic_id, "family": "decision_comparison",
            "grammar": "decision_comparison_condition_map_v1",
            "scenes": {
                "hook": {"stages": HOOKS[topic_id]},
                "condition_map": {
                    "option_a_label": spec["option_a_label"], "option_b_label": spec["option_b_label"],
                    "conditions": spec["conditions"], "conclusion": spec["conclusion"],
                },
                "payoff": {"stages": [spec["option_a_label"], spec["option_b_label"], spec["conclusion"]]},
            }, "brand_close": BRAND_CLOSE,
        })
    return contracts


def main() -> None:
    results = []
    for contract in build_contracts():
        topic_dir = OUT_ROOT / contract["topic_id"]
        topic_dir.mkdir(parents=True, exist_ok=True)
        (topic_dir / "topic_contract.yaml").write_text(yaml.dump(contract, sort_keys=False), encoding="utf-8")
        report = rfs.run_storyboard(contract, topic_dir / "storyboard")
        (topic_dir / "storyboard_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        results.append(report)
        print(f"  {contract['topic_id']} [{report['grammar']}]: {report['execution_time_seconds']}s")

    summary_path = OUT_ROOT / "decision_comparison_grammar_validation_summary.json"
    summary_path.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
