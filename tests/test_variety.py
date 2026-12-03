"""
tests/test_variety.py
Covers the legacy generator's anti-repetition layer (youtube/variety.py),
its wiring into pipeline._select_topic / generate_script, and the A/B
evaluator's handling of unreadable view counts.

Run: python -m pytest tests/test_variety.py -v
"""

import json
import random
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import ab_test
import generate_script
import pipeline
import variety


def _hist(topics=(), hooks=(), formats=(), titles=()):
    n = max(len(topics), len(hooks), len(formats), len(titles), 1)
    rows = []
    for i in range(n):
        rows.append({
            "topic": topics[i] if i < len(topics) else "",
            "hook": hooks[i] if i < len(hooks) else "",
            "video_format_style": formats[i] if i < len(formats) else "",
            "title_a": titles[i] if i < len(titles) else None,
        })
    return rows


class TestHistory:
    def test_reads_only_successful_rows_for_channel_newest_first(self, tmp_path):
        log = tmp_path / "pipeline_log.jsonl"
        log.write_text("\n".join([
            json.dumps({"timestamp": "2026-01-01", "channel": "tech", "status": "success", "topic": "old"}),
            json.dumps({"timestamp": "2026-03-01", "channel": "tech", "status": "success", "topic": "new"}),
            json.dumps({"timestamp": "2026-02-01", "channel": "tech", "status": "failed", "topic": "fail"}),
            json.dumps({"timestamp": "2026-04-01", "channel": "luxury", "status": "success", "topic": "other"}),
            "not json",
        ]))
        rows = variety.load_history("tech", path=log)
        assert [r["topic"] for r in rows] == ["new", "old"]

    def test_missing_log_is_empty(self, tmp_path):
        assert variety.load_history("tech", path=tmp_path / "nope.jsonl") == []


class TestTopicLibrary:
    def test_every_channel_has_a_large_library(self):
        for ch in ("finance", "tech", "luxury"):
            assert len(variety.load_topic_library(ch)) >= 50, ch

    def test_finance_includes_v2_universe_titles(self):
        lib = variety.load_topic_library("finance")
        assert "How long your emergency fund actually lasts" in lib

    def test_unknown_channel_falls_back_to_seeds(self):
        assert variety.load_topic_library("nochannel", ["a", "b"]) == ["a", "b"]

    def test_tech_library_has_no_stale_years(self):
        for t in variety.load_topic_library("tech"):
            assert "2025" not in t


class TestPickFresh:
    def test_never_picks_recent(self):
        rng = random.Random(0)
        for _ in range(200):
            assert variety.pick_fresh(["a", "b", "c"], ["a", "b"], cooldown=5, rng=rng) == "c"

    def test_case_and_whitespace_insensitive(self):
        assert variety.pick_fresh(["Topic One", "x"], ["topic  one"], cooldown=5) == "x"

    def test_all_on_cooldown_returns_least_recent(self):
        # newest first: c was used most recently, a longest ago
        assert variety.pick_fresh(["a", "b", "c"], ["c", "b", "a"], cooldown=5) == "a"

    def test_never_used_beats_everything_when_all_blocked_by_cooldown(self):
        assert variety.pick_fresh(["a", "z"], ["a"], cooldown=0) in ("a", "z")

    def test_empty_candidates(self):
        assert variety.pick_fresh([], ["a"], cooldown=5) is None


class TestSelection:
    def test_topic_avoids_last_45_uploads(self):
        lib = variety.load_topic_library("luxury")
        recent = lib[:variety.TOPIC_COOLDOWN]
        hist = _hist(topics=recent)
        rng = random.Random(1)
        for _ in range(100):
            assert variety.select_topic("luxury", [], hist, rng=rng) not in recent

    def test_preferred_topic_used_only_if_not_recent(self):
        hist = _hist(topics=["hot topic"])
        assert variety.select_topic("tech", [], hist, preferred=["hot topic"]) != "hot topic"
        assert variety.select_topic("tech", [], [], preferred=["hot topic"]) == "hot topic"

    def test_format_never_repeats_last_two(self):
        hist = _hist(formats=["the_math", "a_vs_b"])
        rng = random.Random(2)
        for _ in range(100):
            assert variety.select_format(hist, rng=rng) not in ("the_math", "a_vs_b")

    def test_hook_avoids_recent(self):
        hooks = ["h1", "h2", "h3"]
        assert variety.select_hook(hooks, _hist(hooks=["h1", "h2"])) == "h3"

    def test_pipeline_select_topic_uses_cooldown(self):
        hist = _hist(topics=variety.load_topic_library("tech")[:40])
        with patch.object(pipeline.random, "random", return_value=0.99):
            topic = pipeline._select_topic("tech", "tech", ["seed"], hist)
        assert topic not in [h["topic"] for h in hist]


class TestStyleGuidance:
    def test_includes_format_recent_titles_and_year(self):
        hist = _hist(titles=["Old Title One", "Old Title Two"])
        g = variety.build_style_guidance("a_vs_b", hist, now=datetime(2026, 10, 9, tzinfo=timezone.utc))
        assert "Head-to-head" in g
        assert "- Old Title One" in g and "- Old Title Two" in g
        assert "2026" in g
        assert "No first-person income" in g

    def test_no_history_still_valid(self):
        g = variety.build_style_guidance("unknown_format", [])
        assert "RECENTLY PUBLISHED" not in g
        assert "FORMAT:" in g


class TestHookMode:
    def test_default_is_verbatim_for_existing_callers(self):
        p = generate_script._build_user_prompt({"niche": "tech"}, "THE HOOK", "t", None)
        assert "Opening hook to USE (start with this): THE HOOK" in p

    def test_inspiration_mode_does_not_force_hook(self):
        p = generate_script._build_user_prompt({"niche": "tech"}, "THE HOOK", "t", None, hook_mode="inspiration")
        assert "start with this" not in p
        assert "do NOT copy it" in p and "THE HOOK" in p


class TestAbTestViewsUnavailable:
    def _entry(self, used="b"):
        return {"video_id": "v1", "channel": "tech", "title_a": "A", "title_b": "B",
                "title_used": used, "uploaded_at": "2026-01-01T00:00:00+00:00"}

    def test_unreadable_views_do_not_revert_or_inject(self, tmp_path):
        with patch.object(ab_test, "_get_credentials", return_value=MagicMock()), \
             patch.object(ab_test, "build", return_value=MagicMock()), \
             patch.object(ab_test, "_get_video_views", return_value=None), \
             patch.object(ab_test, "_inject_winning_keywords") as mock_inject, \
             patch.object(ab_test, "_send_discord"), \
             patch.object(ab_test, "AB_LOG", tmp_path / "ab.jsonl"):
            result = ab_test._evaluate_test(self._entry())
        assert result["views"] is None
        assert result["decision"] == "views_unavailable"
        mock_inject.assert_not_called()

    def test_low_views_are_recorded_and_the_title_is_left_alone(self, tmp_path):
        yt = MagicMock()
        with patch.object(ab_test, "_get_credentials", return_value=MagicMock()), \
             patch.object(ab_test, "build", return_value=yt), \
             patch.object(ab_test, "_get_video_views", return_value=3), \
             patch.object(ab_test, "_inject_winning_keywords"), \
             patch.object(ab_test, "_send_discord"), \
             patch.object(ab_test, "AB_LOG", tmp_path / "ab.jsonl"):
            result = ab_test._evaluate_test(self._entry())
        assert result["decision"] == "kept" and result["views"] == 3
        assert result["winning_title"] == "B"
        yt.videos.return_value.update.assert_not_called()

    def test_get_video_views_returns_none_on_error(self):
        yt = MagicMock()
        yt.videos.return_value.list.return_value.execute.side_effect = RuntimeError("invalid_scope")
        assert ab_test._get_video_views(yt, "v1") is None

    def test_get_video_views_returns_none_when_not_found(self):
        yt = MagicMock()
        yt.videos.return_value.list.return_value.execute.return_value = {"items": []}
        assert ab_test._get_video_views(yt, "v1") is None

    def test_credentials_do_not_pin_scopes(self, monkeypatch):
        monkeypatch.setenv("YOUTUBE_CLIENT_ID", "id")
        monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "secret")
        monkeypatch.setenv("YOUTUBE_REFRESH_TOKEN_TECH", "rt")
        creds = ab_test._get_credentials("tech")
        assert not creds.scopes


class TestHookTopicMatch:
    def test_no_match_without_fallback_returns_empty(self):
        hooks = ["Two people earn the same salary. One retires at 55."]
        assert variety.select_hook(hooks, [], topic="How a wire transfer moves money same-day", fallback=False) == ""

    def test_no_match_with_fallback_keeps_old_behaviour(self):
        hooks = ["Two people earn the same salary. One retires at 55."]
        assert variety.select_hook(hooks, [], topic="wire transfer timing") == hooks[0]

    def test_match_is_preferred(self):
        hooks = ["Your wire transfer can arrive today.", "Two people earn the same salary."]
        assert variety.select_hook(hooks, [], topic="wire transfer timing", fallback=False) == hooks[0]


class TestEmptyHookPrompt:
    def test_empty_inspiration_hook_asks_for_topic_specific_opener(self):
        import generate_script as gs
        prompt = gs._build_user_prompt({"niche": "finance"}, "", "wire vs ACH", None, hook_mode="inspiration")
        assert "specific to THIS topic" in prompt
        assert "Hook style reference" not in prompt

    def test_inspiration_hook_still_passed_when_present(self):
        import generate_script as gs
        prompt = gs._build_user_prompt({"niche": "finance"}, "Example hook.", "wire vs ACH", None, hook_mode="inspiration")
        assert "Hook style reference" in prompt and "Example hook." in prompt


class TestFirstSentence:
    def test_first_sentence(self):
        assert pipeline._first_sentence("Wires settle today.  ACH waits. Here's why.") == "Wires settle today."
        assert pipeline._first_sentence("") == ""


def test_select_topic_prefers_topics_never_published(monkeypatch):
    import random as _r
    monkeypatch.setattr(variety, "load_topic_library", lambda ch, seeds: ["old one", "fresh one"])
    history = [{"topic": "old one"}] * 3
    for seed in range(20):
        assert variety.select_topic("tech", [], history, rng=_r.Random(seed)) == "fresh one"
