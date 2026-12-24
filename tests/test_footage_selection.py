"""Stock footage selection: dedupe across videos, per-search cap, blocklist, resolution floor."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))

import fetch_footage as ff  # noqa: E402


def _clips(query, n, start=0, min_dim=1080, tags=""):
    return [
        {"url": f"https://cdn/{query}/{i}.mp4", "source": "pexels", "id": f"pexels:{query}{i}",
         "page_url": f"https://www.pexels.com/video/{query}-{i}/", "tags": tags,
         "min_dim": min_dim, "query": query}
        for i in range(start, start + n)
    ]


def _run(monkeypatch, tmp_path, pools, blocklist="", **kwargs):
    monkeypatch.setattr(ff, "_search_pexels", lambda kw, count, orient: pools.get(kw, []))
    monkeypatch.setattr(ff, "_search_pixabay", lambda kw, count, orient="vertical": [])
    monkeypatch.setattr(ff, "_download_clip", lambda url, dest: str(dest))
    monkeypatch.setattr(ff, "FOOTAGE_DIR", tmp_path)
    bl = tmp_path / "blocklist.txt"
    bl.write_text(blocklist)
    monkeypatch.setattr(ff, "BLOCKLIST_PATH", bl)
    records = []
    paths = ff.fetch_footage(records_out=records, **kwargs)
    return paths, records


def test_caps_clips_per_search(monkeypatch, tmp_path):
    pools = {q: _clips(q, 6) for q in ["a", "b", "c", "d"]}
    _, recs = _run(monkeypatch, tmp_path, pools, keywords=[], priority_queries=["a", "b", "c", "d"], count=8)
    per_query = {}
    for r in recs:
        per_query[r["query"]] = per_query.get(r["query"], 0) + 1
    assert len(recs) == 8
    assert max(per_query.values()) <= ff.MAX_CLIPS_PER_QUERY


def test_skips_recently_used_clips(monkeypatch, tmp_path):
    pools = {"a": _clips("a", 6)}
    _, recs = _run(monkeypatch, tmp_path, pools, keywords=[], priority_queries=["a"], count=2,
                   exclude_ids={"pexels:a0", "pexels:a1"})
    assert [r["id"] for r in recs] == ["pexels:a2", "pexels:a3"]


def test_blocklist_ids_terms_and_low_res(monkeypatch, tmp_path):
    pools = {"a": _clips("a", 2) + _clips("a", 1, start=2, tags="watermark sample")
             + _clips("a", 1, start=3, min_dim=360) + _clips("a", 2, start=4)}
    _, recs = _run(monkeypatch, tmp_path, pools, blocklist="pexels:a0\nterm:watermark\n",
                   keywords=[], priority_queries=["a"], count=3)
    ids = [r["id"] for r in recs]
    assert "pexels:a0" not in ids and "pexels:a2" not in ids and "pexels:a3" not in ids
    assert ids == ["pexels:a1", "pexels:a4", "pexels:a5"]


def test_falls_back_to_recent_clips_rather_than_failing(monkeypatch, tmp_path):
    pools = {"a": _clips("a", 2)}
    paths, recs = _run(monkeypatch, tmp_path, pools, keywords=[], priority_queries=["a"], count=2,
                       exclude_ids={"pexels:a0", "pexels:a1"})
    assert len(paths) == 2


def test_every_search_gets_a_clip_before_seconds_and_order_is_kept(monkeypatch, tmp_path):
    qs = ["a", "b", "c", "d", "e", "f"]
    pools = {q: _clips(q, 6) for q in qs}
    _, recs = _run(monkeypatch, tmp_path, pools, keywords=[], priority_queries=qs, count=8)
    assert {r["query"] for r in recs} == set(qs)
    order = [qs.index(r["query"]) for r in recs]
    assert order == sorted(order)


def test_a_clip_named_like_the_search_beats_a_loose_match():
    from fetch_footage import clip_fit
    fit = lambda q, slug: clip_fit({"query": q, "page_url": f"https://www.pexels.com/video/{slug}/", "tags": ""})
    assert fit("man testing phone", "a-man-using-modern-diabetes-products-6824129") < fit("man testing phone", "man-using-his-smartphone-7280528")
    assert fit("unlocking phone hand", "a-person-forcing-to-open-the-car-door-8104039") == 0
    assert fit("sim card closeup", "a-person-holding-a-dual-sim-card-holder-slot-4201541") == 2


def test_a_whole_shoot_can_be_blocked_by_its_run_of_ids(tmp_path):
    f = tmp_path / "b.txt"
    f.write_text("pexels:100-103  # one shoot\npexels:7\n")
    ids, _ = ff.load_blocklist(f)
    assert ids == {"pexels:100", "pexels:101", "pexels:102", "pexels:103", "pexels:7"}


def test_pexels_hourly_limit_is_waited_out(monkeypatch):
    import fetch_footage as ff

    class R:
        def __init__(self, code): self.status_code = code
    codes, naps = iter([429, 429, 200]), []
    monkeypatch.setattr(ff, "_waited", 0.0)
    monkeypatch.setenv("PEXELS_WAIT_SECONDS", "600")
    monkeypatch.setattr(ff.requests, "get", lambda *a, **k: R(next(codes)))
    monkeypatch.setattr(ff.time, "sleep", naps.append)
    assert ff._pexels_get().status_code == 200 and naps == [120.0, 120.0]


def test_a_clip_that_does_not_match_its_search_is_the_last_resort(monkeypatch, tmp_path):
    import fetch_footage as ff
    monkeypatch.setattr(ff, "FOOTAGE_DIR", tmp_path)
    monkeypatch.setattr(ff, "_search_pexels", lambda *a: [])
    monkeypatch.setattr(ff, "_search_pixabay", lambda kw, n, o: [
        {"url": f"{kw}-moose", "id": f"pixabay:{kw}1", "source": "pixabay", "query": kw, "tags": "moose, animal", "page_url": ""},
        {"url": f"{kw}-ok", "id": f"pixabay:{kw}2", "source": "pixabay", "query": kw, "tags": kw, "page_url": ""}])
    monkeypatch.setattr(ff, "_download_clip", lambda url, dest: url)
    assert not any("moose" in p for p in ff.fetch_footage(["armchair", "lobby"], count=2))
