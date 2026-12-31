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
  - the same topic or title already went out on that YouTube channel
  - the script shares 30%+ of its 5-word runs with any Short from the last 30 days on any channel (or, for older log rows without a script, the opening line is 60%+ the same), via `youtube/cross_channel.py`. Rotation topics need their own script per channel.
- **Rotation uploads don't notify subscribers.** When a niche's Short posts to another channel (`youtube/experiment.yaml`), the upload sets `notifySubscribers=False`, so the first test audience isn't subscribers of a different lane.
- **Reported, but not held:** stock-only footage, and a topic from the fallback generator.
- **Don't weaken the gate** (thresholds, holds turned into notes, or `POLISH_GATE=warn` in a workflow) without the owner's explicit OK in writing. Add checks freely. If the gate itself errors, the video is held, never waved through.
- **Anything else you release** (long-form, a re-upload, a manual post) gets the same bar before it goes public: check it yourself, and if you can't, keep it private and say why.
- Tests: `PYTHONPATH=youtube python -m pytest tests/test_polish_gate.py`.

## Long-video craft rules (enforced in code)

Owner, Dec 30, 2026: lessons get hard-coded so nobody has to remember them. **A lesson isn't finished until it is a check in the pipeline with a test.** Writing it in a doc is not enough.

| Rule | Enforced by |
| --- | --- |
| Every tip, step and warning is said once | `craft_problems()` in `youtube/longform.py` |
| The cover's number is spoken in the opening | `craft_problems()` |
| A menu path in the narration gets a graphic, and a graphic shows only numbers that are spoken | `craft_problems()`, `youtube/screens.py`. Switches on by itself once the writer's prompt describes graphics (PR 159, waiting on Astra) |
| No stand-in clips (boxes, calculators, fences, rotary phones) and no daylight in a night scene, unless the narration says it | `youtube/clip_rules.py`, on every search and every clip offered |
| Gemini can watch the video before release | `review_parts()` saves small clips with each build |

- A draft that breaks a rule is rewritten, then repaired up to twice. Anything still left is printed in the Discord message as "Fix before scheduling" and logged as `craft_notes`. **Don't schedule a video with open notes.**
- **Before scheduling a long video,** give Gemini the review clips and ask what would raise it to a 9. Put the scores in `docs/channel_reviews/`.
- Don't loosen these checks without the owner's written OK. Add to them freely.
- Tests: `PYTHONPATH=youtube python -m pytest tests/test_craft_rules.py tests/test_screens.py`.

## Wording goes through Astra

- **Owner's standing rule (Dec 27, 2026):** any wording an audience will read or hear that a person or an agent writes or changes by hand is confirmed in ChatGPT Astra 6.3 before it is used: titles, descriptions, captions, first comments, channel bios, cover and thumbnail text, long-form scripts and on-screen text.
- Give Astra the line, where it goes, who reads it and the copy rules. Ask for a score, what reads rough, and smoother options. Keep the smoothest version that still obeys every rule here; Astra never overrides a rule or the owner.
- Record it in the PR or the brief: "Astra 6.3, <date>, <score>".
- **The automated daily Shorts are not blocked by this.** Their scripts and titles are written and checked by the pipeline. The rule applies when someone edits a prompt template, a fixed line, a hook list or a finished script by hand.
- Posting a line exactly as already approved, or fixing a typo, needs no second pass. If Astra can't be reached, keep the approved wording or hold the new line as a draft and say so.
- **Approved but never scored:** a line approved before Dec 27, 2026 with no Astra score on file gets checked before it goes out or is handed to the owner to paste (owner, Dec 29, 2026).

## Know what's out there, never repeat

- **`docs/YOUTUBE_SCHEDULE.md` is the schedule and catalog** for NDCH Finance, Tech and Luxury: the posting times, what's queued, every Short and long-form on each channel, and the topics that have already been repeated. Check it before planning or uploading anything.
- It's generated by `youtube/channel_catalog.py` from the logs. The Daily Upload and Long-form workflows rebuild it after every run, so never edit it by hand. To refresh it locally, run `python youtube/channel_catalog.py --write`.
- Topic picking (`youtube/variety.py`) takes never-published topics first. When a channel's library runs low, add new topics to `youtube/topics/` rather than letting old ones come back.
- Anything uploaded outside the pipeline must be logged, so the catalog and the repeat check can see it.

## Instagram Trial Reels (test openings on strangers)

- `youtube/trial_reels.py` runs a Trial Reels test for every Short that clears the polish gate on a channel with `instagram.trial.enabled` (Tech only for now). The Short posts as a Trial Reel (non-followers only, off the grid), then up to two **flash-forward** openings (one of the Short's own later lines put in front) post 24 h and 48 h later.
- **One variable per test: the opening.** Same caption, same first comment, same video after the opening. Variants are ffmpeg cuts of the finished Short, never new renders or generation spend.
- Every variant goes through `final_qa` and the polish gate holds. A variant that misses a check is dropped, never posted.
- 72 h after each arm posts, `.github/workflows/trial_reels.yml` reads its insights. Winner = longest average watch time with at least 50 reach and a 10 % lead (share rate breaks near-ties). Discord gets the link to tap **Share to everyone** (graduation is MANUAL unless the owner changes it).
- Results: `trial_reels_log.jsonl` and `docs/TRIAL_REELS.md` (generated; don't edit). An opening that wins 60 %+ of 5+ tests is a candidate default; the owner decides.
- If Instagram refuses trials (account not eligible yet), the Short posts as a normal Reel and variants are dropped.
- Tests: `PYTHONPATH=youtube python -m pytest tests/test_trial_reels.py`.

## Books and printables (the B line)

- **They live in the private repo `NDCHVISION/NDCH-B-LINE`** (moved Dec 19, 2026, because this repo is public). Its `AGENTS.md` holds the plan, status log and the quality gate rules. Never put B line files, names, PDFs or listings back here.

## Cadence and trend changes

- **`docs/CADENCE_AND_TREND_RULES.md` holds the hard rules** for posting rhythm and the weekly trend check (Dec 10, 2026): fixed slots over volume, judge on 7-day views, one change at a time with a dated line in its change log, and monitoring that reports but never moves or publishes a video by itself.
- Any change to topics, voice, length, hook, cover or schedule gets its change-log line the day it ships.
