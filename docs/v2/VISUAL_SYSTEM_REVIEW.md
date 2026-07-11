# Visual System Review

Phase 6 of the hardening pass. Reviews the Scene Planner, Media Mixer, duplicate detection, and semantic/novelty scoring built in the original V2 pass ([VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md), `youtube/v2/visual.py`). Per instruction: **only recommend additions that measurably improve quality** — this is a review, and most of it recommends *not* building things yet, with the specific measurement that would justify each one.

## What's working, left alone
- Free-tier-first media mixer priority (Finance→motion graphics, Tech→screen recording, Luxury→stock) — already channel-appropriate, already tested (23 tests), no change.
- Per-scene search query construction — already fixes the confirmed whole-script-keyword-blob problem in the legacy `fetch_footage.py`. No change.
- dHash perceptual duplicate detection — real, working, now hardened with shape validation (this pass's Phase 2). No change to the algorithm itself.

## More asset providers — not now, sized correctly for later
[VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md) already names Coverr and Pixabay Images as documented-but-not-integrated additions. This review doesn't change that recommendation. **Measurement that would justify adding them**: once V2 is live, track `near_duplicate_rate` per channel (already a planned Visual Health dashboard metric, [DASHBOARD_SPEC.md](DASHBOARD_SPEC.md)) for a few weeks. If Luxury (the channel most dependent on stock) shows a rising near-duplicate rate as its asset registry fills up, that's the actual evidence to add a third provider — not a guess made now with zero real usage data.

## Better scene sequencing — not now
The Scene Planner already derives scenes from the script-structure beats (hook/proof/explanation/cta, [SCENE_PLANNER_SPEC.md](SCENE_PLANNER_SPEC.md)). A more sophisticated sequencing model (e.g. optimizing transition order for retention) would require real audience-retention data broken down by scene position — which doesn't exist yet (Studio Analytics-tab integration is still a documented gap, [OPEN_QUESTIONS.md](../audits/OPEN_QUESTIONS.md)). Building sequencing optimization before that data exists would be tuning against a guess. **Not recommended until retention-by-scene-position data is flowing.**

## Better pacing — not now, same reasoning
[CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md) already encodes per-channel pacing intent (Finance fast, Tech demonstration-paced, Luxury deliberate) as qualitative guidance for script/scene generation. Making pacing *adaptive* (e.g. shortening scenes automatically based on measured drop-off) is the same "needs real retention data first" gate as sequencing above.

## Better novelty scoring — one measurable, low-risk addition worth flagging for a future PR (not built here)
`SceneRecord.novelty_score` is currently populated by the caller (in `dry_run.py`'s stub, hand-set) — in a live system, the real source would be `visual.py`'s perceptual-hash comparison against the channel's recent catalog, converted to a 0-10 novelty score (e.g. `10 - (near_duplicate_hamming_distance / max_distance * 10)`, clamped). This conversion function doesn't exist yet. **Recommended as a small, isolated follow-up** (a single pure function, easily tested, no architecture change) once real perceptual hashes are flowing from live-generated assets — not speculative here since it's trivial to add exactly when needed.

## Better stock diversification — see "more asset providers" above; same gate.

## Summary
Nothing in the visual system is being changed in this hardening pass beyond what Phase 2 already fixed (hash validation) — every other candidate improvement in this review is real, specific, and explicitly deferred behind a named measurement that doesn't exist yet. This is the "don't over-engineer" instruction applied literally: recommending five hypothetical improvements with no data to justify any of them would be exactly the kind of speculative complexity the mission prohibits.
