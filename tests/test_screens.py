"""On-screen graphics in long videos: only what is said, placed on the words, one at a time."""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import screens  # noqa: E402
import studio_render as sr  # noqa: E402

TEXT = ("For an iPhone, Apple's current erase path is Settings, General, Transfer or Reset iPhone, then Erase All "
        "Content and Settings. Tom Hanks was Harry Lauder in 2014.")
PATH = {"at": "Apple’s current erase path is Settings", "title": "Erase an iPhone", "kind": "path",
        "rows": ["Settings", "General", "Transfer or Reset iPhone", "Erase All Content and Settings"]}


def words(text, step=0.4):
    return [{"word": w, "start": i * step, "end": (i + 1) * step - 0.02} for i, w in enumerate(text.split())]


def test_a_good_graphic_passes_with_either_apostrophe():
    assert screens.problems({"text": TEXT, "graphics": [PATH]}) == []


@pytest.mark.parametrize("change,why", [
    ({"at": "words nobody says"}, "never says"),
    ({"rows": [["Fee", "$45"]]}, "numbers nobody says: 45"),
    ({"rows": ["x" * 41]}, "over 40"),
    ({"rows": []}, "needs 1 to 5"),
    ({"title": ""}, "title"),
])
def test_bad_graphics_are_named_and_dropped(change, why):
    section = {"text": TEXT, "graphics": [{**PATH, **change}, PATH]}
    assert why in " ".join(screens.problems(section)) and screens.usable(section) == [PATH]


def test_placed_on_the_words_and_never_two_at_once():
    w = words(TEXT)
    second = {"at": "Transfer or Reset iPhone", "title": "Too soon", "rows": ["General"]}
    got = screens.schedule([second, PATH], w, 0.0, w[-1]["end"] + 5)
    assert [g["title"] for g in got] == ["Erase an iPhone"]
    assert abs(got[0]["start"] - (w[3]["start"] - 0.1)) < 0.01
    said = {x["word"].strip(",."): x["start"] for x in reversed(w)}
    assert screens.rows_shown(got[0], got[0]["start"]) == 1
    assert screens.rows_shown(got[0], said["General"] - 0.2) == 1 and screens.rows_shown(got[0], said["General"]) == 2
    assert screens.rows_shown(got[0], got[0]["end"] - 1) == 4


@pytest.mark.parametrize("channel", ["finance", "tech", "luxury"])
def test_card_draws_for_every_channel(channel):
    card = screens.panel({**PATH, "rows": [["Tom Hanks", "Harry Lauder"], "General"]}, 2, sr.BRAND[channel], sr.LAYOUT["long"])
    assert card.shape[2] == 4 and card[..., 3].max() > 200 and card.shape[1] < 1920


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_a_long_section_renders_with_a_graphic(tmp_path):
    clip, voice, out = (str(tmp_path / n) for n in ("c.mp4", "v.wav", "o.mp4"))
    w = words(TEXT)
    end = w[-1]["end"] + 1
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30:d={end}", clip], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=200:d={end}", voice], check=True)
    done = sr.render([clip], w, voice, out, "tech", video_format="long", music=False, subscribe=False,
                     encode_preset="ultrafast", graphics=[PATH])
    assert done["graphics"] == 1 and Path(out).stat().st_size > 10_000
