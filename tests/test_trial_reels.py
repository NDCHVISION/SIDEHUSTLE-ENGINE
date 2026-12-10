"""Instagram Trial Reels lane (youtube/trial_reels.py)."""
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
import yaml

import trial_reels as tr
import upload_instagram as ig


def W(text, t0=0.0, step=0.3):
    out, t = [], t0
    for w in text.split():
        out.append({"word": w, "start": round(t, 3), "end": round(t + step - 0.05, 3)})
        t += step
    return out


SCRIPT = ("Your phone is leaking data right now. "
          "Hackers stole 3 billion passwords last year. "
          "Do you reuse the same password everywhere? "
          "Turn on two factor on every account you own. "
          "Follow for more tips like this.")


def test_sentences_split_on_end_punctuation():
    s = tr.sentences(W(SCRIPT))
    assert [x["text"].split()[0] for x in s] == ["Your", "Hackers", "Do", "Turn", "Follow"]
    assert s[1]["start"] < s[1]["end"] <= s[2]["start"]


def test_flash_lines_never_first_line_or_cta_and_prefer_number():
    picks = tr.pick_flash_lines(W(SCRIPT), 2)
    labels = [p["label"] for p in picks]
    texts = [p["text"] for p in picks]
    assert labels[0] == "flash_number" and "3 billion" in texts[0]
    assert labels[1] == "flash_you" and texts[1].startswith("Do you")
    assert all(not t.startswith("Your phone") and "Follow" not in t for t in texts)
    for p in picks:  # cut ends before the next word starts: never mid-word
        assert p["end"] <= p["cut_end"] <= p["end"] + 0.25


def test_flash_lines_respect_length_limits():
    long = "Intro line here now. " + " ".join(["word"] * 20) + " 5 times."
    assert tr.pick_flash_lines(W(long), 2) == []


def test_decide_needs_reach_and_margin():
    arm = lambda l, w, r, s=0.0: {"label": l, "metrics": {"avg_watch_s": w, "reach": r, "share_rate": s}}
    assert tr.decide([arm("control", 9, 400), arm("flash_number", 12, 380)])["winner"] == "flash_number"
    assert tr.decide([arm("control", 10, 400), arm("flash_you", 10.5, 400)])["verdict"] == "too close"
    # within the margin, a clearly better share rate still decides it
    assert tr.decide([arm("control", 10, 400, 0.01), arm("flash_you", 10.5, 400, 0.03)])["winner"] == "flash_you"
    assert tr.decide([arm("control", 9, 400), arm("flash_you", 30, 10)])["verdict"] == "not enough reach"


def test_tally_counts_entries_and_wins():
    rows = [{"channel": "tech", "winner": "flash_number",
             "arms": [{"label": "control", "status": "posted"}, {"label": "flash_number", "status": "posted"},
                      {"label": "flash_you", "status": "dropped"}]}]
    t = tr.tally(rows)
    assert t["tech:flash_number"] == {"entered": 1, "won": 1}
    assert t["tech:control"] == {"entered": 1, "won": 0}
    assert "tech:flash_you" not in t


def test_trial_container_sends_trial_params_and_flags_refusal(monkeypatch):
    sent = {}

    class R:
        def __init__(self, ok):
            self.ok, self.status_code, self.text = ok, 200 if ok else 400, "nope"

        def json(self):
            return {"id": "c1"} if self.ok else {"error": {"message": "trial reels not available"}}

    def post(url, data=None, timeout=None):
        sent.update(data)
        return R(sent.get("ok", True))

    monkeypatch.setattr(ig.requests, "post", post)
    assert ig._create_container("u", "t", "cap", "https://x/v.mp4", trial="MANUAL") == "c1"
    assert json.loads(sent["trial_params"]) == {"graduation_strategy": "MANUAL"}
    assert "share_to_feed" not in sent
    monkeypatch.setattr(ig.requests, "post", lambda *a, **k: R(False))
    with pytest.raises(ig.TrialUnavailable):
        ig._create_container("u", "t", "cap", "https://x/v.mp4", trial="SS_PERFORMANCE")
    with pytest.raises(ValueError):
        ig._create_container("u", "t", "cap", "https://x/v.mp4", trial="AUTO")


def test_tech_trial_settings():
    s = tr.settings("tech")
    assert s == {"enabled": True, "graduation": "MANUAL", "variants": 2}
    assert tr.settings("finance")["enabled"] is False


def test_post_due_posts_only_due_arms(monkeypatch):
    now = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    tests = [{"caption": "c", "graduation": "MANUAL", "arms": [
        {"label": "flash_number", "status": "queued", "url": "u1", "due": (now - timedelta(hours=1)).isoformat()},
        {"label": "flash_you", "status": "queued", "url": "u2", "due": (now + timedelta(hours=5)).isoformat()}]}]
    saved, removed = {}, []
    monkeypatch.setattr(tr, "load_tests", lambda ch: tests)
    monkeypatch.setattr(tr, "save_tests", lambda ch, t: saved.setdefault("t", t))
    monkeypatch.setattr(ig, "publish_reel", lambda ch, cap, video_url="", trial=None: {"media_id": "m", "permalink": "p"})
    monkeypatch.setattr(ig, "unhost_video", removed.append)
    assert tr.post_due("tech", now) == 1
    a1, a2 = saved["t"][0]["arms"]
    assert a1["status"] == "posted" and a1["media_id"] == "m" and "url" not in a1
    assert a2["status"] == "queued" and removed == ["u1"]


def test_post_due_never_writes_when_store_unreadable(monkeypatch):
    monkeypatch.setattr(tr, "load_tests", lambda ch: None)
    monkeypatch.setattr(tr, "save_tests", lambda ch, t: pytest.fail("must not write"))
    assert tr.post_due("tech") == 0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_flash_variant_is_line_plus_full_short(tmp_path):
    src = tmp_path / "s.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=6",
                    "-f", "lavfi", "-i", "sine=frequency=330:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(src)], check=True)
    out = tr.build_flash_variant(str(src), 3.0, 5.0, str(tmp_path / "v.mp4"))
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                             capture_output=True, text=True).stdout)
    assert 7.8 <= d <= 8.3
