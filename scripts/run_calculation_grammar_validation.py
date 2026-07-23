"""
scripts/run_calculation_grammar_validation.py
NDCH Finance exemplar-promotion mission — validates the new
calculation_curve_v1 grammar against 3 real topics: the two required
exemplars (calc_mortgage_amortization, calc_emergency_fund_runway) plus
one additional audited topic (calc_debt_payoff_timeline).

Every value is computed via youtube/v2/evidence.py's real
remaining_loan_balance() function — never hand-picked.

Run: PYTHONPATH=youtube python scripts/run_calculation_grammar_validation.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
from v2.evidence import remaining_loan_balance  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import run_family_storyboard as rfs  # noqa: E402

OUT_ROOT = Path(__file__).parent.parent / "docs" / "v2" / "finance_production" / "calculation_grammar_validation"
BRAND_CLOSE = {"text": "NDCH Finance", "subtext": "the systems behind money and wealth"}


def build_contracts() -> list[dict]:
    # 1. calc_mortgage_amortization — declining balance, $350,000 @ 6.5%, 30yr, sampled every 3 years
    mortgage_years = list(range(0, 31, 3))
    mortgage_vals = [round(remaining_loan_balance(350000, 0.065, 30, y)) for y in mortgage_years]
    contract1 = {
        "topic_id": "calc_mortgage_amortization", "family": "calculation",
        "grammar": "calculation_curve_v1",
        "scenes": {
            "hook": {"stages": ["$350,000 MORTGAGE", "WHAT'S LEFT OVER 30 YEARS"]},
            "curve": {
                "label": "MORTGAGE BALANCE", "values": mortgage_vals, "time_labels": mortgage_years,
                "threshold_index": len(mortgage_vals) - 1, "threshold_label": "PAID OFF",
            },
            "payoff": {"stages": ["30 YEARS TO ZERO", "MOST INTEREST PAID EARLY"]},
        }, "brand_close": BRAND_CLOSE,
    }

    # 2. calc_emergency_fund_runway — depletion curve, $18,000 fund, $3,600/month essentials
    fund_start, monthly_expense = 18000, 3600
    runway_months = fund_start / monthly_expense  # 5.0
    fund_months = list(range(0, 6))
    fund_vals = [max(0, round(fund_start - monthly_expense * m)) for m in fund_months]
    contract2 = {
        "topic_id": "calc_emergency_fund_runway", "family": "calculation",
        "grammar": "calculation_curve_v1",
        "scenes": {
            "hook": {"stages": ["$18,000 SAVED", "$3,600/MONTH ESSENTIALS"]},
            "curve": {
                "label": "FUND BALANCE", "values": fund_vals, "time_labels": fund_months,
                "threshold_index": len(fund_vals) - 1, "threshold_label": "RUNWAY ENDS",
            },
            "payoff": {"stages": ["RUNWAY", f"{runway_months:.1f} MONTHS"]},
        }, "brand_close": BRAND_CLOSE,
    }

    # 3. calc_debt_payoff_timeline — declining balance, $8,000 @ 22% APR, 3yr, sampled every 3 months
    debt_months = list(range(0, 37, 3))
    debt_vals = [round(remaining_loan_balance(8000, 0.22, 3, m / 12)) for m in debt_months]
    contract3 = {
        "topic_id": "calc_debt_payoff_timeline", "family": "calculation",
        "grammar": "calculation_curve_v1",
        "scenes": {
            "hook": {"stages": ["$8,000 CARD BALANCE", "22% APR"]},
            "curve": {
                "label": "CARD BALANCE", "values": debt_vals, "time_labels": debt_months,
                "threshold_index": len(debt_vals) - 1, "threshold_label": "PAID OFF",
            },
            "payoff": {"stages": ["36 MONTHS TO ZERO", "AT THE MINIMUM PAYMENT FLOOR"]},
        }, "brand_close": BRAND_CLOSE,
    }

    return [contract1, contract2, contract3]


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

    summary_path = OUT_ROOT / "calculation_grammar_validation_summary.json"
    summary_path.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
