# GPT-6.3 Astra in SIDEHUSTLE-ENGINE: plan

Owner asked 2026-12-19. Model facts, the free trial and the shared rules are in the hub's plan:
`NDCHVISION/NDCH-DREAMFORGE-ENGINE` `docs/ASTRA_PLAN.md` (PR #557). This file covers the daily Shorts
(NDCH Finance, Tech, Luxury) and long-form.

Mark each step `[x]` with the date and proof when done. `[~]` = partial. Nothing here weakens
`youtube/polish_gate.py`; Astra can only add holds, never remove one.

## Phase 0: free (ChatGPT plan, no API key)

- [ ] **Codex code review on for this repo** (owner: Codex settings > Code review > this repo, Automatic
      reviews on). Codex reads the Review guidelines in `AGENTS.md` (added with this plan).
- [~] **Hand test in ChatGPT on 5 Shorts** (kit ready 2026-12-19: `docs/ASTRA_SHORTS_TRIAL_KIT.md`; waiting on the owner's run): the 2 best and 2 weakest by `averageViewPercentage` in
      `analytics_*.json`, plus 1 recent Short that the polish gate held. Ask Astra, blind, to mark where a
      viewer would swipe away and why. Compare against what actually happened in the retention data. Record in
      `docs/ASTRA_TRIAL_<date>.md`. Continue only if it points at real drop points more often than not.

## Phase 1: if the hand test earns it (needs `OPENAI_API_KEY` repo secret and the owner's yes on spend)

- [ ] **Second eye in the polish gate** (`youtube/astra_eye.py`, step 9d after `polish_gate.py`). Astra
      watches the final file with `video_read` and returns structured JSON: frozen or broken frames the
      ffmpeg checks miss, voice and picture out of sync, on-screen text that contradicts the script, an
      opening that doesn't stop the scroll. Its findings become HOLD reasons in the same Discord message.
      If the call fails, the video is held, never waved through (same rule as the gate itself).
- [ ] **Retention autopsy** (weekly, alongside `analytics_loop.py`). For each Short with enough views, pull
      its per-second retention curve (YouTube Analytics `audienceWatchRatio` by `elapsedVideoTimeRatio`),
      give Astra the video plus the curve, and ask what is on screen and in the audio at each sharp drop.
      Output: `docs/RETENTION_AUTOPSY.md` (generated, never hand-edited), with one recurring cause per row.
      A cause that repeats across 5+ Shorts goes to the owner as a candidate rule, following the
      one-change-at-a-time rule in `docs/CADENCE_AND_TREND_RULES.md`.
- [ ] **Trial Reels opener pre-screen.** `pick_flash_lines` in `youtube/trial_reels.py` picks flash-forward
      lines by rule (a number, a "you" line). Add Astra as a ranker over a wider candidate pool, then keep
      the top 2. The live Trial Reels test still decides the winner; Astra only chooses better contestants.
      Log both the rule pick and the Astra pick, so after 10 tests we can see whether Astra's picks win
      more often. If they don't, remove it.

## Phase 2: agents (Codex cloud, codex-action, persistent mode)

- [ ] **Gate guard** (`codex-action` on PRs touching `youtube/polish_gate.py`, `youtube/final_qa.py`,
      or their tests; the B line quality gate now lives in the private `NDCH-B-LINE` repo): warn in the PR if a threshold loosens or a
      hold becomes a note. Both gates forbid that without the owner's written OK; this checks it by machine.
- [ ] **Topic library refill (persistent mode, monthly).** A Codex cloud task: read
      `docs/YOUTUBE_SCHEDULE.md`, the analytics files and `docs/RETENTION_AUTOPSY.md`, then open one PR
      adding never-used topics to `youtube/topics/` per channel, ranked toward what held viewers. Rotation
      topics get their own script angle per channel (cross-channel repeat rule). The owner merges.
- [ ] **Long-form retention editor.** `youtube/longform.py` already runs an editor, fact-check and
      retention pass on the script. Add a post-render pass where Astra watches the finished long-form and
      flags dead stretches and visual repeats before upload, as HOLD reasons.

## Change log

- 2026-12-19: plan written; Review guidelines added to `AGENTS.md`.
