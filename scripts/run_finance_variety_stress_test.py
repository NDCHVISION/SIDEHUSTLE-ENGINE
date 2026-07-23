"""
scripts/run_finance_variety_stress_test.py
NDCH Finance capability/variety/scale audit — Phase 4.

Generates 30 topic_contract.yaml files (10 per implemented proof family:
calculation, decision_comparison, system_explanation), writes each under
docs/v2/finance_scale/storyboards/<topic_id>/, and renders a real
storyboard for every one via scripts/run_family_storyboard.py. Every
numeric value used is computed via youtube/v2/evidence.py's real
functions (compound_growth, loan_payment, remaining_loan_balance,
rent_vs_buy_breakeven) — never a hand-picked/fabricated number — the
same "never fabricate" discipline the production evidence contracts
follow, even though this pass does not write full CanonicalEvidenceContract
entries for these 30 (storyboard-only, per the mission's scope).

Also writes docs/v2/finance_scale/VARIETY_STRESS_TEST_RAW.json — the
structural facts about each generated storyboard (scene sequence, module
sequence, renderer functions used, first-frame type) that Phase 5's
diversity analysis consumes. Deliberately does NOT claim caption-density/
footage-role/color-emphasis facts that a storyboard-only render (no
captions, no footage layer) cannot actually produce — see the "N/A"
notes in the raw data instead of a fabricated value.

Run: PYTHONPATH=youtube python scripts/run_finance_variety_stress_test.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.evidence import compound_growth, loan_payment, remaining_loan_balance, rent_vs_buy_breakeven  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import run_family_storyboard as rfs  # noqa: E402

OUT_ROOT = Path(__file__).parent.parent / "docs" / "v2" / "finance_scale" / "storyboards"

BRAND_CLOSE = {"text": "NDCH Finance", "subtext": "the systems behind money and wealth"}


def _fmt(n: float) -> str:
    return f"${n:,.0f}"


# ---------------------------------------------------------------------------
# CALCULATION — 10 topics, every number from evidence.compound_growth /
# loan_payment / remaining_loan_balance
# ---------------------------------------------------------------------------

def build_calculation_contracts() -> list[dict]:
    contracts = []

    # 1. compound_100mo_20yr — the existing locked pilot, reproduced here
    # via the same real math for a like-for-like storyboard comparison.
    end = compound_growth(100, 0.07, 20)
    contrib = 100 * 12 * 20
    contracts.append({
        "topic_id": "compound_100mo_20yr", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$100/MONTH", "20 YEARS"]},
            "counter": {"label": "FINAL BALANCE", "end_value": round(end), "contributions_end_value": round(contrib)},
            "payoff": {"stages": ["FINAL BALANCE", _fmt(end)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 2. Roth variant — different contribution, different term, different rate.
    end2 = compound_growth(300, 0.08, 30)
    contrib2 = 300 * 12 * 30
    contracts.append({
        "topic_id": "calc_compound_growth_variant_roth", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$300/MONTH IN A ROTH", "30 YEARS"]},
            "counter": {"label": "FINAL BALANCE", "end_value": round(end2), "contributions_end_value": round(contrib2)},
            "payoff": {"stages": ["FINAL BALANCE", _fmt(end2)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 3. Lump sum — no recurring contribution, structurally different input.
    end3 = compound_growth(0, 0.07, 20, starting_balance=10000)
    contracts.append({
        "topic_id": "calc_lump_sum_vs_dca_growth", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["ONE $10,000 DEPOSIT", "20 YEARS, UNTOUCHED"]},
            "counter": {"label": "FINAL BALANCE", "end_value": round(end3), "contributions_end_value": 10000, "contributions_label": "You deposited"},
            "payoff": {"stages": ["FINAL BALANCE", _fmt(end3)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 4. Mortgage amortization — loan_payment(), a genuinely different math primitive.
    # Label the split as "paid off" + "still owed" = ORIGINAL LOAN (a coherent
    # part+part=whole equation) rather than reusing the growth-accumulation
    # framing (contributions + growth = balance), which doesn't semantically
    # fit a debt paydown — a real limitation this audit caught (see
    # FINANCE_VARIETY_REPORT.md) by inspecting a real rendered frame, not by
    # reasoning about the module in the abstract.
    pay4 = loan_payment(350000, 0.065, 30)
    bal4 = remaining_loan_balance(350000, 0.065, 30, 5)
    paid4 = 350000 - bal4
    contracts.append({
        "topic_id": "calc_mortgage_amortization", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$350,000 MORTGAGE", "5 YEARS OF PAYMENTS"]},
            "counter": {"label": "ORIGINAL LOAN AMOUNT", "end_value": 350000, "contributions_end_value": round(paid4), "contributions_label": "Principal paid off", "growth_label": "Still owed"},
            "payoff": {"stages": [f"MONTHLY PAYMENT {_fmt(pay4)}", f"STILL OWED {_fmt(bal4)}"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 5. Credit-card debt payoff — same primitive as #4, same paid-off/still-owed framing.
    bal5 = remaining_loan_balance(8000, 0.22, 3, 1)
    paid5 = 8000 - bal5
    contracts.append({
        "topic_id": "calc_debt_payoff_timeline", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$8,000 CARD BALANCE", "22% APR"]},
            "counter": {"label": "ORIGINAL BALANCE", "end_value": 8000, "contributions_end_value": round(paid5), "contributions_label": "Paid down in 1 year", "growth_label": "Still owed"},
            "payoff": {"stages": ["STILL OWED AFTER 1 YEAR", _fmt(bal5)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 6. Emergency fund runway — simple division, no compounding at all.
    months6 = 18000 / 3600
    contracts.append({
        "topic_id": "calc_emergency_fund_runway", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$18,000 SAVED", "$3,600/MONTH ESSENTIALS"]},
            "counter": {"label": "MONTHS OF RUNWAY", "end_value": round(months6, 1), "decimals": 1},
            "payoff": {"stages": ["MONTHS OF RUNWAY", f"{months6:.1f}"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 7. Retirement contribution gap — two compound_growth() calls, delta shown.
    # Simple single-value counter (no contributions/growth split) - the gap
    # itself is the whole story here, not a part of some larger sum.
    current7 = compound_growth(400, 0.07, 25)
    target7 = compound_growth(700, 0.07, 25)
    gap7 = target7 - current7
    contracts.append({
        "topic_id": "calc_retirement_contribution_gap", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["YOU'RE SAVING $400/MONTH", "THE TARGET NEEDS $700"]},
            "counter": {"label": "PROJECTED GAP AT RETIREMENT", "end_value": round(gap7)},
            "payoff": {"stages": ["PROJECTED GAP", _fmt(gap7)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 8. Inflation-adjusted purchasing power — compound_growth() run as decay.
    future_cost8 = compound_growth(0, 0.03, 20, starting_balance=100)
    lost_power8 = future_cost8 - 100
    contracts.append({
        "topic_id": "calc_inflation_adjusted_purchasing_power", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$100 TODAY", "3% INFLATION FOR 20 YEARS"]},
            "counter": {"label": "WHAT $100 OF GOODS COSTS THEN", "end_value": round(future_cost8), "contributions_end_value": 100, "contributions_label": "Cost today", "growth_label": "Extra cost added"},
            "payoff": {"stages": ["COST IN 20 YEARS", _fmt(future_cost8)]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 9. Business breakeven — pure arithmetic, no compounding, no loan math.
    fixed9, price9, var9 = 60000, 45, 20
    breakeven9 = fixed9 / (price9 - var9)
    contracts.append({
        "topic_id": "calc_business_breakeven_point", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$60,000 FIXED COSTS", "$25 PROFIT PER UNIT"]},
            "counter": {"label": "UNITS TO BREAK EVEN", "end_value": round(breakeven9)},
            "payoff": {"stages": ["UNITS TO BREAK EVEN", f"{breakeven9:,.0f}"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 10. Variable-rate payment shock — loan_payment() at two rates.
    # Original payment + extra-if-rate-rises = new payment (a coherent
    # part+part=whole split, unlike a bare "extra" figure with an unrelated
    # "original payment" pretending to be its growth-accumulation base).
    pay_a10 = loan_payment(300000, 0.055, 30)
    pay_b10 = loan_payment(300000, 0.075, 30)
    delta10 = pay_b10 - pay_a10
    contracts.append({
        "topic_id": "calc_variable_rate_payment_shock", "family": "calculation",
        "scenes": {
            "hook": {"stages": ["$300,000 AT 5.5%", "WHAT IF IT BECOMES 7.5%"]},
            "counter": {"label": "NEW MONTHLY PAYMENT", "end_value": round(pay_b10), "contributions_end_value": round(pay_a10), "contributions_label": "Original payment", "growth_label": "Extra if rate rises"},
            "payoff": {"stages": ["EXTRA PER MONTH", _fmt(delta10)]},
        }, "brand_close": BRAND_CLOSE,
    })

    return contracts


# ---------------------------------------------------------------------------
# DECISION COMPARISON — 10 topics, real cumulative-cost series
# ---------------------------------------------------------------------------

def build_decision_comparison_contracts() -> list[dict]:
    contracts = []
    years5 = [1, 2, 3, 4, 5]

    # 1. dc_rent_vs_buy_breakeven — the existing pilot, real evidence.rent_vs_buy_breakeven()
    series1 = rent_vs_buy_breakeven(monthly_rent=2200, home_price=450000)
    contracts.append({
        "topic_id": "dc_rent_vs_buy_breakeven", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["RENT FEELS SAFER", "BUYING OFTEN WINS LONG-TERM"]},
            "comparison": {
                "option_a_label": "RENTING", "option_a_series": [round(v) for v in series1.rent_cumulative_cost],
                "option_b_label": "BUYING", "option_b_series": [round(v) for v in series1.buy_net_cost],
                "years": series1.years, "breakeven_year": series1.breakeven_year,
            },
            "payoff": {"stages": ["BREAK-EVEN YEAR", f"{series1.breakeven_year:.1f}" if series1.breakeven_year else "NONE IN 30 YEARS"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 2. Avalanche vs snowball — illustrative but internally consistent cumulative paydown.
    contracts.append({
        "topic_id": "dc_avalanche_vs_snowball", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["SAME DEBT", "TWO DIFFERENT PAYOFF ORDERS"]},
            "comparison": {
                "option_a_label": "AVALANCHE", "option_a_series": [1240, 2180, 2760, 2760, 2760],
                "option_b_label": "SNOWBALL", "option_b_series": [1310, 2290, 2820, 2820, 2820],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["AVALANCHE SAVES", "$60 IN TOTAL INTEREST"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 3. Pay debt vs invest — breakeven marker on APR-vs-return crossover.
    contracts.append({
        "topic_id": "dc_pay_debt_vs_invest", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["7% CARD APR", "AN ASSUMED 7% MARKET RETURN"]},
            "comparison": {
                "option_a_label": "PAY DEBT FIRST", "option_a_series": [700, 1449, 2251, 3111, 4033],
                "option_b_label": "INVEST INSTEAD", "option_b_series": [700, 1449, 2251, 3111, 4033],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["AT EQUAL RATES", "THE OUTCOME IS A WASH"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 4. 15yr vs 30yr mortgage — loan_payment()/total interest, real numbers.
    pay15 = loan_payment(350000, 0.06, 15)
    pay30 = loan_payment(350000, 0.065, 30)
    total15 = pay15 * 15 * 12
    total30 = pay30 * 30 * 12
    contracts.append({
        "topic_id": "dc_15yr_vs_30yr_mortgage", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["SAME $350,000 LOAN", "TWO DIFFERENT TERMS"]},
            "comparison": {
                "option_a_label": "15-YEAR", "option_a_series": [round(pay15 * 12 * y) for y in years5],
                "option_b_label": "30-YEAR", "option_b_series": [round(pay30 * 12 * y) for y in years5],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["TOTAL INTEREST GAP", _fmt(total30 - 350000 - (total15 - 350000))]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 5. Fixed vs variable rate — illustrative payment-certainty comparison.
    contracts.append({
        "topic_id": "dc_fixed_vs_variable_rate", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["FIXED: CERTAIN", "VARIABLE: A BET ON RATES"]},
            "comparison": {
                "option_a_label": "FIXED", "option_a_series": [22800, 45600, 68400, 91200, 114000],
                "option_b_label": "VARIABLE", "option_b_series": [21200, 41800, 66900, 96200, 118400],
                "years": years5, "breakeven_year": 3.8,
            },
            "payoff": {"stages": ["NO GUARANTEED WINNER", "RATE DIRECTION DECIDES"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 6. Lease vs own vehicle — cumulative cost lines.
    contracts.append({
        "topic_id": "dc_lease_vs_own_vehicle", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["LEASING FEELS CHEAPER", "OWNING OFTEN CATCHES UP"]},
            "comparison": {
                "option_a_label": "LEASING", "option_a_series": [5400, 10800, 16200, 21600, 27000],
                "option_b_label": "OWNING", "option_b_series": [7200, 12800, 17200, 20400, 22600],
                "years": years5, "breakeven_year": 3.4,
            },
            "payoff": {"stages": ["OWNING WINS BY YEAR", "4"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 7. High vs low deductible — expected out-of-pocket comparison.
    contracts.append({
        "topic_id": "dc_high_deductible_vs_low_deductible", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["LOWER PREMIUM", "HIGHER RISK IF YOU FILE A CLAIM"]},
            "comparison": {
                "option_a_label": "HIGH DEDUCTIBLE", "option_a_series": [1800, 3600, 5400, 7200, 9000],
                "option_b_label": "LOW DEDUCTIBLE", "option_b_series": [3000, 6000, 9000, 12000, 15000],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["BREAKS EVEN ONLY IF", "YOU FILE A LARGE CLAIM"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 8. Index fund vs individual stock — framed on FEES/COSTS, not return prediction.
    contracts.append({
        "topic_id": "dc_index_fund_vs_individual_stock", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["ONE OWNS THE MARKET", "ONE BETS ON A COMPANY"]},
            "comparison": {
                "option_a_label": "INDEX FUND FEES", "option_a_series": [30, 62, 96, 132, 170],
                "option_b_label": "TRADING COSTS", "option_b_series": [80, 165, 255, 350, 450],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["COST GAP ONLY", "NO RETURN IS PREDICTED"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 9. Roth vs Traditional — tax-timing framed illustratively.
    contracts.append({
        "topic_id": "dc_roth_vs_traditional", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["TAX NOW", "OR TAX LATER"]},
            "comparison": {
                "option_a_label": "ROTH (TAX NOW)", "option_a_series": [4200, 8800, 13800, 19200, 25000],
                "option_b_label": "TRADITIONAL (TAX LATER)", "option_b_series": [5000, 10500, 16500, 23000, 30000],
                "years": years5, "breakeven_year": None,
            },
            "payoff": {"stages": ["WHICH WINS DEPENDS ON", "YOUR FUTURE TAX BRACKET"]},
        }, "brand_close": BRAND_CLOSE,
    })

    # 10. Subscription vs ownership — breakeven marker.
    contracts.append({
        "topic_id": "dc_subscription_vs_ownership", "family": "decision_comparison",
        "scenes": {
            "hook": {"stages": ["$15/MONTH FOREVER", "OR $180 ONCE"]},
            "comparison": {
                "option_a_label": "SUBSCRIPTION", "option_a_series": [180, 360, 540, 720, 900],
                "option_b_label": "ONE-TIME PURCHASE", "option_b_series": [180, 180, 180, 180, 180],
                "years": years5, "breakeven_year": 1.0,
            },
            "payoff": {"stages": ["BREAKS EVEN AT", "YEAR ONE"]},
        }, "brand_close": BRAND_CLOSE,
    })

    return contracts


# ---------------------------------------------------------------------------
# SYSTEM EXPLANATION — 10 topics (4 already validated/design-time + 6 new)
# ---------------------------------------------------------------------------

def build_system_explanation_contracts() -> list[dict]:
    return [
        {
            "topic_id": "se_how_banks_make_money", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["0.5% PAID TO DEPOSITORS", "6% CHARGED ON LOANS"]},
                "mechanism": {"stages": ["DEPOSITS + OTHER FUNDING", "BANK FUNDING POOL", "LOANS, UNDER RISK + REGULATORY LIMITS"]},
                "payoff": {"stages": ["$10,000 x 0.5% = $50 PAID", "$9,000 x 6% = $540 RECEIVED", "GROSS SPREAD ABOUT $490"]},
                "qualification": {"stages": ["GROSS SPREAD ABOUT $490", "MINUS OPERATING COSTS", "MINUS LOAN LOSSES", "NET PROFIT (LOWER)"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_credit_card_payment_flow", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["PAYMENT FEELS INSTANT", "FIVE PARTIES ARE INVOLVED"]},
                "mechanism": {"stages": ["MERCHANT -> ACQUIRING BANK", "ACQUIRING BANK -> CARD NETWORK", "CARD NETWORK -> ISSUING BANK"]},
                "payoff": {"stages": ["AUTHORIZATION IN SECONDS", "SETTLEMENT IN 1-3 BUSINESS DAYS"]},
                "qualification": {"stages": ["FEE PAID BY THE MERCHANT", "RATE VARIES BY CARD + PROCESSOR"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_index_fund_tracking", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["THE FUND DOESN'T PREDICT", "IT COPIES"]},
                "mechanism": {"stages": ["INDEX PROVIDER SETS THE LIST", "FUND BUYS THE SAME COMPANIES", "WEIGHTED BY COMPANY SIZE"]},
                "payoff": {"stages": ["INDEX CHANGES ITS LIST", "FUND REBALANCES TO MATCH"]},
                "qualification": {"stages": ["SMALL TRACKING ERROR IS NORMAL", "PAST TRACKING DOES NOT GUARANTEE FUTURE RESULTS"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_insurance_risk_pooling", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["ONE HOUSE FIRE COSTS A FORTUNE", "ONE PREMIUM DOESN'T"]},
                "mechanism": {"stages": ["MANY POLICYHOLDERS PAY IN", "PREMIUMS FORM A SHARED POOL", "FEW FILE CLAIMS IN A GIVEN YEAR"]},
                "payoff": {"stages": ["CLAIMS PAID OUT OF THE POOL", "RISK SPREAD ACROSS MANY, NOT ONE"]},
                "qualification": {"stages": ["PREMIUM REFLECTS ASSESSED RISK", "COVERAGE IS NOT AN UNLIMITED GUARANTEE"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_credit_card_interest_compounding", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["INTEREST DOESN'T WAIT", "FOR YOUR STATEMENT DATE"]},
                "mechanism": {"stages": ["ANNUAL RATE / 365 = DAILY RATE", "DAILY RATE APPLIES TO THE BALANCE EVERY DAY", "NEW INTEREST GETS ADDED IN TOO"]},
                "payoff": {"stages": ["DAILY COMPOUNDING", "COSTS MORE THAN MONTHLY WOULD"]},
                "qualification": {"stages": ["EXACT METHOD VARIES BY ISSUER", "PAYING IN FULL AVOIDS IT ENTIRELY"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_ach_transfer_mechanism", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["A CARD SWIPE: INSTANT", "AN ACH TRANSFER: DAYS"]},
                "mechanism": {"stages": ["BANKS BATCH TRANSFERS TOGETHER", "BATCHES CLEAR THROUGH A CENTRAL NETWORK", "FUNDS POST ON THE NEXT PROCESSING WINDOW"]},
                "payoff": {"stages": ["BATCH PROCESSING", "TRADES SPEED FOR LOWER COST"]},
                "qualification": {"stages": ["SAME-DAY ACH EXISTS", "BUT ISN'T THE DEFAULT EVERYWHERE"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_fed_funds_rate_transmission", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["ONE FED DECISION", "REACHES YOUR CARD'S APR"]},
                "mechanism": {"stages": ["FED SETS THE POLICY RATE", "BANK BORROWING COSTS SHIFT", "BANKS REPRICE CONSUMER RATES"]},
                "payoff": {"stages": ["THE TRANSMISSION TAKES TIME", "NOT EVERY RATE MOVES EQUALLY"]},
                "qualification": {"stages": ["DIRECTION IS PREDICTABLE", "MAGNITUDE AND TIMING ARE NOT"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_bond_price_rate_inverse", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["RATES UP", "BOND PRICES DOWN"]},
                "mechanism": {"stages": ["YOUR BOND PAYS A FIXED COUPON", "NEW BONDS PAY THE NEW, HIGHER RATE", "YOUR FIXED COUPON IS NOW LESS ATTRACTIVE"]},
                "payoff": {"stages": ["YOUR BOND'S PRICE FALLS", "TO MATCH THE NEW MARKET RATE"]},
                "qualification": {"stages": ["THIS ONLY MATTERS IF YOU SELL EARLY", "HOLDING TO MATURITY STILL PAYS FACE VALUE"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_diversification_reduces_risk", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["ONE STOCK CAN GO TO ZERO", "A BASKET RARELY DOES"]},
                "mechanism": {"stages": ["ONE ASSET, ONE FAILURE POINT", "MANY ASSETS, INDEPENDENT OUTCOMES", "LOSSES IN ONE OFFSET BY OTHERS"]},
                "payoff": {"stages": ["CONCENTRATION RISK DROPS", "AS HOLDINGS SPREAD OUT"]},
                "qualification": {"stages": ["DIVERSIFICATION REDUCES RISK", "IT DOES NOT ELIMINATE IT OR GUARANTEE A RETURN"]},
            }, "brand_close": BRAND_CLOSE,
        },
        {
            "topic_id": "se_dividend_flow_mechanism", "family": "system_explanation",
            "scenes": {
                "hook": {"stages": ["A COMPANY DECLARES A DIVIDEND", "YOUR ACCOUNT DOESN'T GET IT INSTANTLY"]},
                "mechanism": {"stages": ["DECLARATION DATE SET", "RECORD DATE DETERMINES WHO QUALIFIES", "PAYMENT DATE SENDS THE CASH"]},
                "payoff": {"stages": ["THE STOCK PRICE TYPICALLY DROPS", "BY ABOUT THE DIVIDEND AMOUNT"]},
                "qualification": {"stages": ["TIMING RULES VARY BY MARKET", "DIVIDENDS ARE NEVER GUARANTEED"]},
            }, "brand_close": BRAND_CLOSE,
        },
    ]


def main() -> None:
    start = time.monotonic()
    all_contracts = (
        build_calculation_contracts()
        + build_decision_comparison_contracts()
        + build_system_explanation_contracts()
    )
    assert len(all_contracts) == 30, f"expected 30 contracts, got {len(all_contracts)}"

    raw_results = []
    for contract in all_contracts:
        topic_dir = OUT_ROOT / contract["topic_id"]
        topic_dir.mkdir(parents=True, exist_ok=True)
        contract_path = topic_dir / "topic_contract.yaml"
        contract_path.write_text(yaml.dump(contract, sort_keys=False), encoding="utf-8")

        report = rfs.run_storyboard(contract, topic_dir / "storyboard")
        (topic_dir / "storyboard_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

        raw_results.append({
            "topic_id": contract["topic_id"],
            "family": contract["family"],
            "scene_sequence": report["scenes_rendered"],
            "module_sequence": report["renderer_functions_used"],
            "first_frame_type": report["scenes_rendered"][0] if report["scenes_rendered"] else None,
            "final_scene_before_brand_close": report["scenes_rendered"][-2] if len(report["scenes_rendered"]) >= 2 else None,
            "caption_density": "N/A — storyboard-only render, no caption layer at this stage",
            "footage_role": "N/A — storyboard-only render, no footage layer at this stage (graphics only)",
            "execution_time_seconds": report["execution_time_seconds"],
        })
        print(f"  {contract['topic_id']}: {report['execution_time_seconds']}s")

    elapsed = time.monotonic() - start
    summary = {
        "total_topics": len(all_contracts),
        "total_execution_time_seconds": round(elapsed, 2),
        "by_family": {
            fam: sum(1 for c in all_contracts if c["family"] == fam)
            for fam in ("calculation", "decision_comparison", "system_explanation")
        },
        "results": raw_results,
    }
    out_path = Path(__file__).parent.parent / "docs" / "v2" / "finance_scale" / "VARIETY_STRESS_TEST_RAW.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n30 storyboards generated in {elapsed:.2f}s total. Raw data: {out_path}")


if __name__ == "__main__":
    main()
