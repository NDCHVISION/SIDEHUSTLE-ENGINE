import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import variety  # noqa: E402
import generate_script as gs  # noqa: E402

ROOT = Path(__file__).parent.parent


def _h(*titles):
    return [{"title_a": t} for t in titles]


def test_repeated_openers_are_banned():
    hist = _h("Why the Rich Rent Art", "Why the Ultra-Wealthy Fly Private", "How Luxury Homes Sell",
              "Why Some Watches Appreciate", "Why Cashmere Costs More")
    banned = variety.overused_openers(hist)
    assert "why the" in banned          # two-word opener used twice
    assert "why" in banned              # first word used 4 times
    assert "how luxury" not in banned   # used once


def test_guidance_includes_pov_and_title_bans():
    g = variety.build_style_guidance("myth_vs_fact", _h("Why the A", "Why the B"), point_of_view="Decode value.")
    assert "CHANNEL POINT OF VIEW" in g and "Decode value." in g
    assert '"why the"' in g and '"secret"' in g


def test_every_channel_has_a_point_of_view():
    for ch in ("finance", "tech", "luxury"):
        cfg = yaml.safe_load((ROOT / "youtube" / "channels" / f"{ch}.yaml").read_text())
        assert len(cfg["point_of_view"]) > 40


def test_editor_requires_specifics_and_strips_filler():
    assert "Specific, not generic" in gs.EDITOR_PROMPT_SHORT
    assert "No template filler" in gs.EDITOR_PROMPT_SHORT
