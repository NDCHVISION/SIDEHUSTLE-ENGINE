import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import generate_script as gs  # noqa: E402

DRAFT = {
    "title_a": "Draft title", "title_b": "Draft B", "description": "d",
    "script": " ".join(["word"] * 120), "tags": ["t"], "broll_queries": ["q1", "q2"],
}


def _resp(obj):
    r = MagicMock()
    r.choices[0].message.content = json.dumps(obj)
    return r


def test_editor_output_replaces_draft():
    edited = {**DRAFT, "script": " ".join(["tight"] * 80), "title_a": "Better title"}
    with patch.object(gs, "_create_script_completion", return_value=_resp(edited)) as call:
        out = gs._edit_short_script(MagicMock(), DRAFT, "topic", 900)
    assert out["title_a"] == "Better title"
    assert len(out["script"].split()) == 80
    assert call.call_args.args[1] == gs.EDITOR_PROMPT_SHORT


def test_editor_keeps_draft_when_output_too_short_or_broken():
    too_short = {**DRAFT, "script": "only a few words"}
    with patch.object(gs, "_create_script_completion", return_value=_resp(too_short)):
        assert gs._edit_short_script(MagicMock(), DRAFT, "topic", 900) is DRAFT
    with patch.object(gs, "_create_script_completion", side_effect=RuntimeError("down")):
        assert gs._edit_short_script(MagicMock(), DRAFT, "topic", 900) is DRAFT


def test_short_prompt_targets_30s_and_loop():
    assert "70–90 words" in gs.SYSTEM_PROMPT_SHORT
    assert "LOOP LINE" in gs.SYSTEM_PROMPT_SHORT
    assert "100–130" not in gs.SYSTEM_PROMPT_SHORT
