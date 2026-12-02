# Rules for anyone working in this repo (people and AI agents)

## Nothing goes public unless it's polished

Owner's standing rule (Dec 2, 2026): every video has to be polished and on point before it's released. This holds for the daily Shorts, long-form, covers and anything added later.

- **The daily Shorts enforce it in code.** `youtube/polish_gate.py` runs after `final_qa.py` (step 9c in `youtube/pipeline.py`). If a video misses any check, it uploads as **private with no publish time**. It isn't cross-posted and gets no title A/B test. Discord gets a "HELD for review" message with the reasons and the Studio link. The owner fixes or approves it, then makes it public.
- **What holds a video:**
  - any final-check warning: black first frame, a still first second, loudness off −14 LUFS, true peak over −1 dBTP
  - under 1080 px on the short side
  - running outside 15–60 s
  - a black stretch of 0.5 s or more, or a frozen picture of 2 s or more
  - a script outside 60–120 words
  - fewer than 4 distinct clips
- **Reported, but not held:** stock-only footage, and a topic from the fallback generator.
- **Don't weaken the gate** (thresholds, holds turned into notes, or `POLISH_GATE=warn` in a workflow) without the owner's explicit OK in writing. Add checks freely. If the gate itself errors, the video is held, never waved through.
- **Anything else you release** (long-form, a re-upload, a manual post) gets the same bar before it goes public: check it yourself, and if you can't, keep it private and say why.
- Tests: `PYTHONPATH=youtube python -m pytest tests/test_polish_gate.py`.
