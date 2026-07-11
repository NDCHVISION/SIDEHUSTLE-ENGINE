# Live Generation Validation & Canary Rollout Design

Phases 7-8 of the hardening pass. This is a design document — nothing here was executed, since it requires live provider credentials this session doesn't have and would take real, if low-cost, actions (real OpenAI/ElevenLabs calls, a real YouTube upload) that must be human-triggered, not autonomous.

## Phase 7 — Live Generation Validation Workflow

Before any canary publish, every channel must generate multiple real videos using live (already-funded) providers and have each one validated by a human against a fixed checklist — this is the step between `dry_run.py` (stub content, already run and passing, [dry_run_results.json](dry_run_results.json)) and CANARY mode (real upload).

### Design
```
python youtube/v2/dry_run.py --channel finance --count 5 --live
```
`--live` (not built in this PR — specified here) would swap `dry_run.py`'s `STUB_TOPICS`/hand-built content for the real `OpenAIScriptProvider`/`ElevenLabsOrGTTSVoiceProvider` adapters ([`youtube/v2/providers.py`](../../youtube/v2/providers.py), already built and tested against mocked legacy modules) plus real `fetch_footage.py` calls (Pexels/Pixabay, free tier, already funded) — still writing to `LocalFileStorageAdapter` and still **never calling `upload_youtube.py`**. Output: a real generated video file per attempt, held locally for review, never published.

### Validation checklist (per generated video, human-reviewed)
| Check | What to verify |
|---|---|
| Script | Reads naturally aloud; matches the channel's cognitive signature ([CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)); no evidence-validation failures |
| Voice | Correct provider used (ElevenLabs vs. gTTS, per `VOICE_MODE`); audio is intelligible, correctly paced against the script |
| Timing | Total duration within the channel's target range; scene timings sum correctly to the narration |
| Captions | Present, readable, don't obscure key visual content (Quality Gate's new `captions_non_empty` check, this pass's Phase 4, is a necessary but not sufficient proxy — a human still needs to confirm placement/timing) |
| Render | No corrupted frames, no audio/video desync, correct aspect ratio (9:16) |
| Visual quality | Scenes match their `visual_subject`/`visual_action`; free-tier stock footage is actually relevant, not just topically adjacent |
| Proof alignment | Finance: the on-screen number matches the spoken claim; Tech: the screen recording actually shows the claimed capability; Luxury: the visual matches the sourced claim |
| Cost | Actual `GenerationLog.cost_usd` sum for this video matches the estimate in [COST_MODEL.md](COST_MODEL.md) (~$0.005–$0.08) |
| Render time | Wall-clock time from `dry_run.py --live` invocation to output file — informs whether the pipeline fits comfortably inside a GitHub Actions job's time budget |

**Exit criterion for Phase 7**: at least 5 videos per channel pass this checklist with no reject-severity Quality Gate failures, reviewed by a human, before Phase 8 begins.

## Phase 8 — Canary Rollout Design

### Sequence: Finance → Tech → Luxury
Deliberately in this order, **not** starting with Luxury — Luxury is the channel that already works well ([YOUTUBE_PERFORMANCE_AUDIT.md](../audits/YOUTUBE_PERFORMANCE_AUDIT.md)); canarying V2 there first risks visibly regressing the one channel with the least room for the new system to prove itself against a low baseline. Finance and Tech have the most to gain and the least to lose from early V2 exposure.

### Canary mechanics
1. **Unlisted uploads only.** `upload_youtube.py`'s `privacyStatus` (not modified in this PR, confirmed via read) would need a `CANARY_MODE` flag forcing `unlisted` regardless of the channel's normal public-upload behavior — a genuinely new, small, isolated change to that one file, done as its own commit when Phase 8 actually begins (not now, since it's the one part of this design that touches the live upload path this hardening pass has otherwise left untouched).
2. **Manual review before making public.** An unlisted canary video is reviewed against the same checklist as Phase 7, now with real (if early) analytics data (`PerformanceSnapshot` at the 1h/6h horizons) available. A human decides: promote to public, hold, or discard.
3. **Analytics checkpoints.** At 1h, 6h, and 24h post-canary-upload, check: did the `DataState` truth model actually report LIVE data (proving the analytics integration works end-to-end against a real video, not just against `dry_run.py`'s stub)? Any `API_ERROR`/`UNAUTHORIZED` state here is a launch-blocking bug, not a metrics footnote.
4. **Rollback triggers** (any one is sufficient to halt and revert to `V2_*` flags off for that channel):
   - A Quality Gate check that passed in Phase 7 review fails against 2+ consecutive live videos (signals the stub validation missed something real content exposes).
   - `upload_youtube.py` reports an error on any canary upload attempt (idempotency system, this pass's Phase 5, should prevent a duplicate — verify it actually does against a real retry, not just the unit tests).
   - Any secret-shaped string appears in a generated script/description (a live-provider-specific check impossible to fully validate with stub content).
5. **Promotion criteria** (must ALL hold before a channel's first video goes public): 3 consecutive unlisted canaries pass full human review, all 3 show `DataState.LIVE` analytics at the 24h checkpoint, cost-per-video matches [COST_MODEL.md](COST_MODEL.md)'s estimate within 2x, zero rollback triggers fired.

### No automatic production rollout
Every step above ends in a human decision point. Nothing in this design auto-promotes a canary to public, auto-enables a `V2_*` flag, or auto-advances from Finance to Tech to Luxury — each transition is a separate, explicit, human-triggered action, consistent with guardrails #7/#8/#9.
