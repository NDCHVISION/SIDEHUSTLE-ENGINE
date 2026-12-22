"""Per-channel Short length (Luxury ~40 s test)."""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))

import generate_script as gs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_default_is_70_to_90():
    assert gs.short_word_target({}) == (70, 90)
    assert gs.with_word_target(gs.SYSTEM_PROMPT_SHORT, 70, 90) == gs.SYSTEM_PROMPT_SHORT


def test_luxury_runs_100_to_120_and_others_stay_default():
    lux = yaml.safe_load((ROOT / "youtube/channels/luxury.yaml").read_text())
    assert gs.short_word_target(lux) == (100, 120)
    for ch in ("finance", "tech"):
        cfg = yaml.safe_load((ROOT / f"youtube/channels/{ch}.yaml").read_text())
        assert gs.short_word_target(cfg) == (70, 90)


def test_targets_outside_the_polish_gate_are_ignored():
    assert gs.short_word_target({"script_words": [100, 140]}) == (70, 90)
    assert gs.short_word_target({"script_words": [50, 90]}) == (70, 90)


def test_prompts_carry_the_new_target():
    writer = gs.with_word_target(gs.SYSTEM_PROMPT_SHORT, 100, 120)
    editor = gs.with_word_target(gs.EDITOR_PROMPT_SHORT, 100, 120)
    assert "100–120 words total (~45 sec" in writer and "70–90 words total" not in writer
    assert "8. Length: 100–120 words." in editor and "70–90" not in editor
