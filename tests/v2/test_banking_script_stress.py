"""
tests/v2/test_banking_script_stress.py
Pytest wrapper around scripts/run_banking_script_stress_test.py — the
NDCH Proof Engine locked-claim-control mission's 25-variant script-only
stress test, enforced as part of the regular test suite (not just a
manually-run script) so a future regression is caught automatically.

Deliberately deterministic/offline — no LLM calls, no voice synthesis, no
rendering, no paid API usage. Part of the FAST GATE tier (see
docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))

from run_banking_script_stress_test import run_stress_test  # noqa: E402


class TestBankingScriptStressTest:
    def test_25_of_25_variants_pass(self):
        report = run_stress_test(25)
        assert report["fail_count"] == 0
        assert report["pass_count"] == 25

    def test_locked_block_integrity_holds_across_all_variants(self):
        report = run_stress_test(25)
        assert report["locked_block_integrity"] == "PASS"

    def test_all_required_prohibited_examples_are_caught(self):
        report = run_stress_test(25)
        assert report["prohibited_claim_results"]["required_prohibited_examples_all_caught"] is True

    def test_all_required_safe_examples_stay_clean(self):
        report = run_stress_test(25)
        assert report["required_safe_examples_all_clean"] is True

    def test_stress_test_uses_no_paid_provider(self):
        report = run_stress_test(25)
        assert report["provider_cost_usd"] == 0.0
