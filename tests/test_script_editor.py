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


def _choice_resp(content, finish="stop"):
    r = MagicMock()
    r.choices[0].message.content = content
    r.choices[0].finish_reason = finish
    return r


def test_empty_reply_from_new_model_falls_back():
    client = MagicMock()
    client.chat.completions.create.side_effect = [_choice_resp("", "length"), _choice_resp('{"ok": 1}')]
    out = gs._create_script_completion(client, "sys", "user", 900)
    assert out.choices[0].message.content == '{"ok": 1}'
    calls = client.chat.completions.create.call_args_list
    assert calls[0].kwargs["model"] == gs.SCRIPT_MODEL
    assert calls[0].kwargs["max_completion_tokens"] == 900 * gs.REASONING_TOKEN_MULTIPLIER
    assert calls[1].kwargs["model"] == gs.FALLBACK_SCRIPT_MODEL
    assert "max_completion_tokens" in calls[1].kwargs and "temperature" not in calls[1].kwargs


def test_no_default_model_is_one_openai_is_retiring():
    import shorts_covers as sc
    retiring = {"gpt-4o", "gpt-4.1", "gpt-4.1-mini", "gpt-4o-mini", "gpt-5", "gpt-5-mini",
                "gpt-5-nano", "o3"}
    assert gs.FALLBACK_SCRIPT_MODEL not in retiring
    assert gs.FALLBACK_SCRIPT_MODEL != gs.SCRIPT_MODEL
    assert not retiring & set(sc.JUDGE_MODELS)


def test_non_empty_reply_is_used_directly():
    client = MagicMock()
    client.chat.completions.create.return_value = _choice_resp('{"script": "x"}')
    gs._create_script_completion(client, "sys", "user", 900)
    assert client.chat.completions.create.call_count == 1
