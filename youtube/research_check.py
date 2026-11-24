"""
youtube/research_check.py
Live check that Perplexity research works for every channel and format.
Run from Actions -> "Research Check". Exits 1 if any call comes back empty.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from research import research_topic  # noqa: E402

CHECKS = [
    ("finance", "short", "why your credit score drops when you close a card"),
    ("tech", "short", "how to see every app that has your location"),
    ("luxury", "short", "why Hermès makes you buy other items before a Birkin"),
    ("finance", "long", "RSUs explained: how restricted stock units are taxed"),
]

failed = 0
for niche, depth, topic in CHECKS:
    brief = research_topic(topic, niche, depth=depth)
    ok = len(brief) > (800 if depth == "long" else 150)
    failed += not ok
    print(f"{'OK  ' if ok else 'FAIL'} {niche:8} {depth:5} {len(brief):5} chars | {topic}")
    if depth == "long" and brief:
        print("     sources cited:", brief.count("\n- http"))
sys.exit(1 if failed else 0)
