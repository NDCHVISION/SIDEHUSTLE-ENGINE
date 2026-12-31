import json
import sys

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import longform as lf  # noqa: E402


def _script(words_per_section=230, n=6):
    return {
        "title_a": "New car depreciation explained", "description": "d" * 50,
        "thumbnail_texts": ["BAG OR CAR?"],
        "sections": [{"title": f"Part {i}", "text": " ".join(["w"] * words_per_section), "broll": ["car lot"]} for i in range(n)],
    }


def test_timestamps_and_chapters():
    assert lf.format_timestamp(0) == "0:00"
    assert lf.format_timestamp(75.4) == "1:15"
    assert lf.format_timestamp(3725) == "1:02:05"
    ch = lf.build_chapters(["Hook", "Math", "Close"], [31.2, 200.0, 60.0])
    assert ch.splitlines() == ["Chapters:", "0:00 Hook", "0:31 Math", "3:51 Close"]


def test_validate_script():
    assert lf.validate_script(_script()) == []
    assert any("words" in p for p in lf.validate_script(_script(words_per_section=50)))
    assert any("sections" in p for p in lf.validate_script(_script(n=3, words_per_section=400)))


def test_next_topic_skips_done(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("finance:\n  - A\n  - B\n")
    assert lf.next_topic("finance", f, log=[]) == "A"
    assert lf.next_topic("finance", f, log=[{"channel": "finance", "topic": "A"}]) == "B"


def test_thumbnail_renders_all_variants_without_photo(tmp_path):
    from PIL import Image
    for v in "ABC":
        out = lf.render_thumbnail(None, "Handbags beat cars", v, "luxury", str(tmp_path / f"{v}.jpg"))
        im = Image.open(out)
        assert im.size == (1280, 720)
        assert Path(out).stat().st_size < 2 * 1024 * 1024


def test_long_upload_is_not_tagged_as_short():
    from unittest.mock import MagicMock, patch
    import upload_youtube as uy
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), patch.object(uy, "_resumable_upload", return_value="v"):
        uy.upload_video("rsus-explained.mp4", "RSUs Explained", "d", [], "finance", privacy_status="private", category_id="27", is_short=False)
    body = yt.videos().insert.call_args.kwargs["body"]
    assert "#Shorts" not in body["snippet"]["title"]
    assert body["status"]["privacyStatus"] == "private"


def test_topics_file_has_every_channel():
    import yaml
    data = yaml.safe_load(lf.TOPICS_FILE.read_text())
    assert all(len(data[c]) >= 3 for c in ("finance", "luxury", "tech"))


def test_weekly_schedule():
    assert [lf.channel_for_weekday(d) for d in range(7)] == ["finance", None, "tech", None, "luxury", None, None]


def test_place_pending_covers_retries_only_unset(tmp_path, monkeypatch):
    from unittest.mock import patch
    monkeypatch.setattr(lf, "ROOT", tmp_path)
    (tmp_path / "c.jpg").write_bytes(b"x")
    log = tmp_path / "log.jsonl"
    rows = [{"channel": "finance", "video_id": "a", "covers": ["c.jpg"], "thumbnail_set": False},
            {"channel": "tech", "video_id": "b", "covers": ["c.jpg"], "thumbnail_set": True}]
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with patch.object(lf, "set_thumbnail", return_value=True) as st:
        assert lf.place_pending_covers(log) == 1
    st.assert_called_once()
    assert all(r["thumbnail_set"] for r in lf.read_log(log))


def test_long_videos_always_upload_private():
    src = Path(lf.__file__).read_text()
    assert 'privacy_status="private"' in src and "publish_at" not in src


# --- 8:00 floor -------------------------------------------------------------

def _sections(words):
    return [{"title": f"S{i}", "text": " ".join(["w"] * n), "broll": ["x"]} for i, n in enumerate(words)]


def test_no_expansion_when_long_enough():
    assert lf.plan_expansion(_sections([80, 220, 220, 220, 220, 220, 70]), [35, 88, 88, 88, 88, 88, 35]) == []


def test_finance_nov22_case_gets_deepened_body_sections_only():
    # Nov 22 Finance: 1,218 words read in 449 s (7:29).
    words = [80, 170, 190, 160, 200, 180, 168, 70]
    secs = [w / sum(words) * 449 for w in words]
    plan = lf.plan_expansion(_sections(words), secs)
    idx = [i for i, _ in plan]
    assert 0 not in idx and len(words) - 1 not in idx           # opening and closing untouched
    assert idx[0] == 3                                           # thinnest body section first
    assert all(add <= lf.MAX_ADD_WORDS_PER_SECTION for _, add in plan)
    wps = sum(words) / 449
    added_s = sum(add for _, add in plan) / wps
    assert 449 + added_s >= lf.TARGET_SECONDS                   # enough to clear the target


def test_length_floor():
    assert lf.length_problem(479.9) and "8:00" in lf.length_problem(479.9)
    assert lf.length_problem(480) is None


class _Resp:
    def __init__(self, content):
        self.choices = [type("C", (), {"message": type("M", (), {"content": content})()})()]


def test_expand_section_accepts_a_real_addition(monkeypatch):
    import generate_script as gs
    data = {"sections": _sections([80, 150, 70])}
    new_text = " ".join(["w"] * 230)
    monkeypatch.setattr(gs, "_create_script_completion",
                        lambda *a, **k: _Resp(json.dumps({"text": new_text, "broll": ["a", "b"]})))
    out = lf.expand_section(None, data, 1, 80, "facts")
    assert out["text"] == new_text and out["broll"] == ["a", "b"] and out["title"] == "S1"


def test_expand_section_rejects_padding_or_no_growth(monkeypatch):
    import generate_script as gs
    data = {"sections": _sections([80, 150, 70])}
    for words in (160, 500):   # barely grew / ballooned
        monkeypatch.setattr(gs, "_create_script_completion",
                            lambda *a, _w=words, **k: _Resp(json.dumps({"text": " ".join(["w"] * _w)})))
        assert lf.expand_section(None, data, 1, 80, "") is None
    monkeypatch.setattr(gs, "_create_script_completion", lambda *a, **k: _Resp("not json"))
    assert lf.expand_section(None, data, 1, 80, "") is None


def test_upload_is_guarded_by_length_floor():
    src = Path(lf.__file__).read_text()
    assert src.index("length_problem(total)") < src.index("video_id = upload_video(")


def test_handmade_script_loads_and_checks(tmp_path):
    import pytest

    good = {**_script(), "channel": "finance", "topic": "Debt avalanche vs snowball", "tags": ["debt"]}
    f = tmp_path / "x.json"
    f.write_text(json.dumps(good))
    assert lf.load_handmade_script(f, "finance")["topic"] == "Debt avalanche vs snowball"
    with pytest.raises(ValueError):
        lf.load_handmade_script(f, "tech")  # wrong channel
    f.write_text(json.dumps({**good, "sections": good["sections"][:2]}))
    with pytest.raises(ValueError):
        lf.load_handmade_script(f, "finance")  # too short
    bad = {**good}
    bad["sections"] = [dict(s) for s in good["sections"]]
    bad["sections"][0]["text"] += " it costs £100 a month"
    f.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        lf.load_handmade_script(f, "finance")  # not US


def test_next_handmade_script_skips_made_ones(tmp_path, monkeypatch):
    import longform
    folder = tmp_path / "finance"
    folder.mkdir()
    for name in ("b-second.json", "a-first.json", "c-third.json"):
        (folder / name).write_text("{}")
    monkeypatch.setattr(longform, "HANDMADE_DIR", tmp_path)
    log = [{"channel": "finance", "script_file": "youtube/handmade_longform/finance/a-first.json"},
           {"channel": "tech", "script_file": "youtube/handmade_longform/tech/b-second.json"}]
    assert longform.next_handmade_script("finance", log).name == "b-second.json"
    log.append({"channel": "finance", "script_file": "b-second.json"})
    log.append({"channel": "finance", "script_file": "c-third.json"})
    assert longform.next_handmade_script("finance", log) is None
    assert longform.next_handmade_script("luxury", log) is None


# --- Revision pass (research -> draft -> revise) ---------------------------------

def _resp(obj):
    from unittest.mock import MagicMock
    r = MagicMock()
    r.choices[0].message.content = json.dumps(obj) if not isinstance(obj, str) else obj
    r.choices[0].finish_reason = "stop"
    return r


def _revise_with(monkeypatch, reply, draft=None):
    import generate_script as gs
    from unittest.mock import MagicMock
    draft = draft or {**_script(), "title_b": "B", "tags": ["cars"]}
    monkeypatch.setattr(gs, "_create_script_completion", lambda *a, **k: _resp(reply))
    return draft, lf.revise_script(MagicMock(), draft, "New car depreciation", "brief: cars lose value")


def test_revision_applied_and_audit_kept(monkeypatch):
    edited = {**_script(words_per_section=240), "title_a": "New Car Depreciation: The First Year",
              "edit_notes": ["sharper hook", "loop paid off"],
              "fact_audit": [{"claim": "20% first year", "status": "supported"},
                             {"claim": "made-up stat", "status": "removed"}]}
    draft, out = _revise_with(monkeypatch, edited)
    assert out["title_a"] == "New Car Depreciation: The First Year"
    assert out["revision"]["applied"] is True
    assert len(out["revision"]["fact_audit"]) == 2
    assert out["title_b"] == "B"                      # keys the editor left out stay from the draft
    assert "edit_notes" not in out and "fact_audit" not in out


def test_revision_dashes_are_stripped_not_rejected(monkeypatch):
    edited = _script(words_per_section=240)
    edited["sections"][0]["text"] = "Two cars — one loses 20% " + edited["sections"][0]["text"]
    _, out = _revise_with(monkeypatch, edited)
    assert out["revision"]["applied"] is True
    assert "—" not in out["sections"][0]["text"]


def test_revision_falls_back_on_section_count_change(monkeypatch):
    draft, out = _revise_with(monkeypatch, _script(words_per_section=300, n=5))
    assert out["revision"]["applied"] is False
    assert out["sections"] == draft["sections"]


def test_revision_falls_back_when_too_short(monkeypatch):
    draft, out = _revise_with(monkeypatch, _script(words_per_section=100))
    assert out["revision"]["applied"] is False and out["sections"] == draft["sections"]


def test_revision_falls_back_on_new_banned_wording_or_non_us(monkeypatch):
    edited = _script(words_per_section=240)
    edited["sections"][1]["text"] += " Cut through the noise."
    draft, out = _revise_with(monkeypatch, edited)
    assert out["revision"]["applied"] is False
    edited = _script(words_per_section=240)
    edited["sections"][1]["text"] += " It costs £300 a year."
    draft, out = _revise_with(monkeypatch, edited)
    assert out["revision"]["applied"] is False


def test_revision_falls_back_on_bad_json(monkeypatch):
    draft, out = _revise_with(monkeypatch, "not json")
    assert out["revision"]["applied"] is False and out["title_a"] == draft["title_a"]


def test_style_problems_flags_owner_rules():
    good = _script()
    assert lf.style_problems(good) == []
    bad = _script()
    bad["title_a"] = "Cars – a trap"
    bad["sections"][0]["text"] += " Let's dive in."
    probs = lf.style_problems(bad)
    assert any("dash" in p for p in probs) and any("let's dive in" in p for p in probs)


def test_api_route_runs_revision_and_saved_scripts_skip_it():
    src = Path(lf.__file__).read_text()
    api = src.index("data = write_script(channel, cfg, topic, research)")
    assert src.index("data = revise_script(", api) < src.index('(work / "script.json")', api)
    assert '"api_research_draft_revise"' in src and '"chatgpt_saved"' in src


# --- Long-form inventory: selection and preflight must not spend credits. ---

def test_available_topics_keep_order_and_compare_both_titles(tmp_path):
    f = tmp_path / "queue.yaml"
    f.write_text("""tech:
  - "Phone storage: changed brief"
  - "Can I trust this backup? New example"
  - "My router's update"
  - "One new choice? Original"
  - "ONE new choice? Same question, new copy"
  - "Another option"
""")
    log = [{"channel": "tech", "topic": "PHONE STORAGE: old angle",
            "title": "Can I trust this backup?", "title_b": "My router’s update!"},
           {"channel": "finance", "topic": "Another option"}]
    assert lf.available_topics("tech", f, log) == ["One new choice? Original", "Another option"]


def test_reviewed_aliases_match_older_saved_scripts():
    aliases = [
        ("Debt avalanche vs. snowball: the math, the psychology, and which to pick",
         "Debt avalanche vs debt snowball: which pays off debt faster and cheaper"),
        ("High-yield savings vs. money market funds: where your emergency fund should live",
         "High-yield savings vs money market account vs money market fund: where to park cash"),
        ("What Michelin inspectors actually look for, from the first bite to the bill",
         "Michelin inspectors: how anonymous inspectors award stars"),
        ("Why the ultra-wealthy avoid logos: quiet luxury and the signals only insiders read",
         "Quiet luxury: why the most expensive brands hide their logos"),
        ("The tipping and service habits of the very wealthy, and what they reveal",
         "The tipping habits of the wealthy: who they tip"),
    ]
    for old, new in aliases:
        assert lf._topic_keys(old) & lf._topic_keys(new)


def test_low_water_warning_and_hard_stop(tmp_path, capsys):
    import pytest
    f = tmp_path / "q.yaml"
    f.write_text("tech:\n" + "".join(f"  - Brief {i}\n" for i in range(lf.REFILL_AT + 2)))
    assert lf.next_topic("tech", f, []) == "Brief 0"
    assert "warning" not in capsys.readouterr().out
    log = [{"channel": "tech", "topic": f"Brief {i}"} for i in range(lf.REFILL_AT + 2)]
    assert lf.next_topic("tech", f, log[:1]) == "Brief 1"
    assert f"Only {lf.REFILL_AT} tech briefs" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="No unused"):
        lf.next_topic("tech", f, log)


def test_saved_priority_renames_and_preview_agree(tmp_path, monkeypatch, capsys):
    import pytest
    folder = tmp_path / "tech"
    folder.mkdir()
    log = [{"channel": "tech", "topic": "Done", "script_file": "old.json"}]
    monkeypatch.setattr(lf, "_selection_log", lambda: log)
    monkeypatch.setattr(lf, "HANDMADE_DIR", tmp_path)
    monkeypatch.setattr(lf, "TOPICS_FILE", tmp_path / "t.yaml")
    lf.TOPICS_FILE.write_text("tech:\n  - Done\n  - Fresh\n  - New brief\n")
    for name, label in [("copy", "DONE!"), ("next", "Fresh"), ("same", "Fresh")]:
        (folder / f"{name}.json").write_text(json.dumps({**_script(), "channel": "tech", "topic": label}))
    assert lf.show_topic_queue("tech")
    preview = capsys.readouterr().out
    assert "2 unused (saved: 1, briefs: 1)" in preview and "Next: next.json" in preview
    chosen, path, data = lf._choose_input("tech", None, None, log)
    assert chosen == "Fresh" and Path(path).name == "next.json" and data["topic"] == chosen
    with pytest.raises(RuntimeError, match="Already uploaded"):
        lf.make_long_video("tech", script_file="old.json")
    with pytest.raises(RuntimeError, match="repeated"):
        lf.make_long_video("tech", script_file=str(folder / "copy.json"))
    log.append({"channel": "tech", "topic": "Fresh", "script_file": path})
    assert lf._choose_input("tech", None, None, log) == ("New brief", None, None)


def test_preflight_stops_before_services_and_reports_empty(tmp_path, monkeypatch, capsys):
    import pytest
    monkeypatch.setattr(lf, "HANDMADE_DIR", tmp_path)
    monkeypatch.setattr(lf, "LOG_FILE", tmp_path / "history.jsonl")
    monkeypatch.setattr(lf, "TOPICS_FILE", tmp_path / "queue.yaml")
    lf.TOPICS_FILE.write_text('tech:\n  - "Used"\n')
    with pytest.raises(RuntimeError, match="verify the catalog"):
        lf.make_long_video("tech")
    lf.LOG_FILE.write_text(json.dumps({"channel": "tech", "topic": "Used"}))
    assert not lf.show_topic_queue("tech")
    assert "EMPTY" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="No unused"):
        lf.make_long_video("tech")
    with pytest.raises(RuntimeError, match="repeated"):
        lf.make_long_video("tech", topic="USED!")
    lf.TOPICS_FILE.write_text("tech:\n  - null\n")
    with pytest.raises(ValueError, match="Invalid tech brief"):
        lf.make_long_video("tech")


def test_cli_inventory_uses_no_generation(monkeypatch, capsys):
    import runpy
    import pytest
    monkeypatch.setattr(sys, "argv", ["longform.py", "--topic-queue"])
    # Isolate the CLI from the live catalog so normal production depletion
    # never breaks this test, and fail if preview tries to reach the network.
    from unittest.mock import patch
    real = Path.read_text

    def fixture(path, *args, **kwargs):
        if path == lf.LOG_FILE:
            return json.dumps({"channel": "tech", "topic": "Old"})
        if path == lf.TOPICS_FILE:
            return "tech: [New]\nfinance: [Savings]\nluxury: [Suite]\n"
        return real(path, *args, **kwargs)

    with patch.object(Path, "read_text", fixture), patch.object(Path, "glob", return_value=[]), \
         patch.object(lf.requests.sessions.Session, "request", side_effect=AssertionError("unexpected network")):
        with pytest.raises(SystemExit) as exit_status:
            runpy.run_path(lf.__file__, run_name="__main__")
    assert exit_status.value.code == 0
    output = capsys.readouterr().out
    assert "tech: 1 unused" in output and "Next: New" in output
    assert "finance: 1 unused" in output and "luxury: 1 unused" in output


# --- Story mode (Luxury long-form pilot, Dec 23, 2026) ---------------------------

def _sent_to_model(monkeypatch, cfg):
    """The user messages the writer and the editor get for this channel config."""
    import sys
    import types
    from unittest.mock import MagicMock
    import generate_script as gs
    sent = []

    def fake(client, system, user, max_tokens):
        sent.append(user)
        return _resp(_script())

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(OpenAI=MagicMock()))
    monkeypatch.setattr(gs, "_create_script_completion", fake)
    draft = lf.write_script("luxury", cfg, "A hotel arrival", "brief")
    lf.revise_script(MagicMock(), draft, "A hotel arrival", "brief", "", lf.style_rules(cfg))
    return sent


def test_story_rules_reach_writer_and_editor(monkeypatch):
    sent = _sent_to_model(monkeypatch, {"longform_style": "story"})
    assert len(sent) == 2 and all("STORY SHAPE" in u and "HONEST SCENES" in u for u in sent)


def test_other_channels_keep_the_explainer(monkeypatch):
    assert all("STORY SHAPE" not in u for u in _sent_to_model(monkeypatch, {}))
    assert lf.style_rules(lf.load_channel_config("luxury"))
    assert not lf.style_rules(lf.load_channel_config("finance"))
    assert not lf.style_rules(lf.load_channel_config("tech"))


def test_video_keeps_its_keyword_name_without_music(tmp_path):
    joined, out = tmp_path / "joined.mp4", tmp_path / "old-phone-trade-in.mp4"
    joined.write_bytes(b"video")
    assert str(lf.mix_music(str(joined), None, str(out))) == str(out) and out.read_bytes() == b"video"


def test_replaces_frees_only_the_rejected_video():
    log = [{"channel": "luxury", "video_id": "A"}, {"channel": "luxury", "video_id": "B"}]
    assert lf.without_replaced(log, "A", "luxury") == [log[1]]
    with pytest.raises(RuntimeError):
        lf.without_replaced(log, "A", "tech")


def test_replacing_a_replacement_clears_the_whole_chain():
    log = [{"channel": "luxury", "video_id": "A"}, {"channel": "luxury", "video_id": "B", "replaces": "A"},
           {"channel": "luxury", "video_id": "C"}]
    assert lf.without_replaced(log, "B", "luxury") == [log[2]]


def test_sections_get_enough_clips_to_avoid_repeats():
    assert lf.clips_needed(27) == 6 and lf.clips_needed(45) == 10 and lf.clips_needed(78) == 14


def test_foreign_money_is_blocked_but_dollars_are_not():
    import fetch_footage as ff
    ids, terms = ff.load_blocklist()
    def why(slug):
        return ff._clip_block_reason({"id": "pexels:1", "url": "u", "page_url": f"https://www.pexels.com/video/{slug}-1/"},
                                     set(), ids, terms, set(), set())
    assert why("counting-polish-zloty-in-leather-wallet") and why("hand-holding-philippine-peso-banknotes")
    assert why("stack-of-euro-banknotes") and not why("european-old-town-at-dusk")
    assert not why("a-person-counting-us-dollar-bills") and "pexels:34987234" in ids


def test_a_story_that_keeps_disclaiming_is_rejected():
    import longform as lf
    good = {"sections": [{"text": "Picture a guest. She's invented. The rest is real."}]}
    bad = {"sections": [{"text": "In this fictional example, published standards apply. Available sources do not establish a universal rule."}]}
    assert lf.story_problems(good) == []
    assert lf.story_problems(bad)


def test_saved_script_picks_its_own_objects_and_covers_do_not_repeat(monkeypatch):
    import heroes
    import longform as lf
    monkeypatch.setattr(heroes, "available", lambda: {"bell", "key", "vault", "suitcase"})
    data = {"title_a": "Inside a hotel suite", "sections": [{"text": ""}, {"text": ""}], "section_objects": ["bell", "vault"]}
    monkeypatch.setattr(lf, "read_log", lambda *a: [{"channel": "luxury", "cover_object": "bell", "title": "Tipping"}])
    assert lf.hero_for("luxury", "", data, 0) != "bell"
    assert lf.hero_for("luxury", "Anything", data, 1) == "vault"
    assert lf.hero_for("luxury", "", {**data, "cover_object": "bell"}, 0) == "bell"


def test_longform_on_hold_reads_channel_config(tmp_path, monkeypatch):
    (tmp_path / "finance.yaml").write_text("longform_on_hold: true\n", encoding="utf-8")
    (tmp_path / "tech.yaml").write_text("niche: tech\n", encoding="utf-8")
    monkeypatch.setattr(lf, "CHANNELS_DIR", tmp_path)
    assert lf.longform_on_hold("finance") is True
    assert lf.longform_on_hold("tech") is False
    assert lf.longform_on_hold("luxury") is False  # no config file


def test_finance_longform_is_on_hold_tech_and_luxury_are_not():
    assert lf.longform_on_hold("finance") is True
    assert lf.longform_on_hold("tech") is False
    assert lf.longform_on_hold("luxury") is False


def _saved(name):
    return json.loads((Path(lf.HANDMADE_DIR) / name).read_text(encoding="utf-8"))


def test_craft_check_catches_the_trade_in_repeats_and_its_cover_number():
    found = " ".join(lf.craft_problems(_saved("tech/old-phone-trade-in.json")))
    assert "repeats 'Erase Without Deleting Copies'" in found and "2,400" in found


def test_craft_check_leaves_the_story_scripts_alone():
    for name in ("billionaire-hotel-check-in", "tipping-habits-of-the-wealthy", "quiet-luxury-no-logos"):
        # its props may still be wrong (the billionaire's rotary phone is), but nothing is said twice
        assert not [p for p in lf.craft_problems(_saved(f"luxury/{name}.json")) if "repeats" in p or "cover" in p]


def test_revision_keeps_the_drafts_graphics():
    src = Path(lf.__file__).read_text(encoding="utf-8")
    assert 's.setdefault("graphics", old.get("graphics") or [])' in src and "graphics=screens.usable(sec)" in src
