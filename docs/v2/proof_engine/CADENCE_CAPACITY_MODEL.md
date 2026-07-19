# NDCH Proof Engine — Cadence Capacity Model

**Target:** 3 videos/day/channel × 3 channels = **9 videos/day** (≈63/week, ≈270/month, ≈3,285/year). **This is a ceiling the engine may not exceed, never a floor it must reach.** Every dimension below extends `docs/v2/finance/FINANCE_CADENCE_CAPACITY.md`'s single-channel model to all three channels; nothing here authorizes increasing cadence today.

**Governing rule (unchanged from the Finance-only model, now applied per-channel independently):** if only 1 of 9 daily slots clears the Quality Gate on a given day, publish 1. The engine must be permitted to refuse every slot beyond what real quality supports, per-channel — a bad day for Finance must never be papered over by publishing extra Tech/Luxury videos instead.

## 1. Validated proof families (the hardest, cross-cutting gate)

- **Per channel:** Finance has 2 validated families (Calculation, Decision Comparison). Tech and Luxury have **zero** — this mission explicitly prohibits beginning either.
- **Readiness threshold for 9/day:** at least 3 validated families **per channel** (matching the single-channel model's own threshold), so 3 same-day videos on one channel don't necessarily repeat a family. At today's state, only Finance is even partway there (2 of 3), and only for one channel.
- **Status: NOT MET for any channel.** This is the dominant blocker, unchanged in kind from the Finance-only model, now multiplied by three.

## 2. Reusable visual modules

- Per `UNIVERSAL_VISUAL_MODULES.md`: 6 of 16 modules require new rendering work (Flow Diagram, Ownership Tree, Risk Map, Behavioral Loop, Cash Flow, Protection Stack, Value-Chain — 7 actually, one is already counted via Cash Flow/Value-Chain reusing Flow). Module count is not the bottleneck once a family is validated — family count is (same conclusion as the Finance-only model, restated here because it still holds at 3x scale).

## 3. Approved topic inventory

- **Per channel:** `NDCH_TOPIC_INVENTORY.md` provides 60 scored candidates per channel (360 total across the 6-family x 3-channel grid... no — 60 per channel x 3 = 180 total), 0 yet promoted to "approved for production."
- **Readiness threshold for 9/day sustained:** ~15-20 approved topics per active family per channel (unchanged ratio from the Finance-only model). At 3/day/channel sustained, a family used once every 3 days burns a 10-topic bench in a month — the same math applies independently per channel.
- **Status: NOT MET for sustained 9/day; sufficient for one controlled pilot.**

## 4-8. Cooldown windows (topic, hook, asset, scene-sequence, graphic-template)

All five cooldown mechanisms (`topics.py`'s `check_topic_cooldown`/`check_hook_cooldown`, the asset-cache's 2-reuse/30-day rule, the per-video same-file tolerance, and "reuse across topics within a content mode is expected") are **channel-parametrized already** — `StorageAdapter.get_recent_topics(channel, cluster, days)` takes channel as a first-class argument, and nothing about the mechanism assumes Finance. **Status: MET for all three channels — infrastructure ready, zero new code required.** This is the one area where going from 1 channel to 3 is free.

## 9. CTA variation

- **Current: one CTA family per channel** (Finance's locked line; Tech/Luxury have no equivalent yet, since neither has been implemented).
- **Readiness threshold:** 2-3 CTA phrasings in rotation, per channel, so a 3-video same-channel same-day batch doesn't end on an identical line. Same threshold as the Finance-only model, now needed x3.
- **Status: NOT MET for any channel.**

## 10. Narrator pacing variation

- Expected to emerge from proof-family variety (per family, pacing differs structurally) rather than needing a separate per-channel mechanism — unchanged conclusion from the Finance-only model, and channel-independent by nature (pacing is a function of scene grammar, not channel identity).
- **Status: emerging, not yet measured, for any channel.**

## 11. Footage diversity

- **Per channel:** Finance has real text-agnostic query pools for its two validated families. Tech and Luxury have none, since neither has real content yet.
- **Readiness threshold:** each channel × family combination needs its own query pool (channel identity changes what's visually appropriate — a "blank planner" query fits Finance's editorial tone; Tech and Luxury will need their own equivalents).
- **Status: NOT MET for Tech/Luxury (nothing built yet); PARTIAL for Finance (2 of 6 families have pools).**

## 12. Quality-gate rejection rate

- No rejection-rate data exists for any channel (both Finance pilots were manually iterated to a pass, which doesn't produce unattended-pipeline rejection statistics — same limitation flagged in the Finance-only model).
- **Status: NOT MET for any channel** — deferred past this mission's stop point, same as before.

## 13. Analytics completeness

- No analytics dashboard exists (target dashboard, not built) for any channel. Cross-channel analytics comparison (which family works best on which channel) is an explicit goal of `NDCH_PROOF_ENGINE_V1.md`'s hierarchy but has zero real data behind it yet.
- **Status: NOT MET for any channel.**

## 14. Production cost

- **Confirmed flat across all 18 channel × family cells** (see `NDCH_TOPIC_INVENTORY.md`'s Production Cost note) — proof-family/channel choice does not change unit economics.
- At $0.05-0.08/video × 9/day × 3 channels ≈ well under $2/day even at full 9/day capacity.
- **Status: MET (not a bottleneck) for all three channels.**

## 15. Render capacity

- Unmeasured for any channel; assumed non-blocking per the Finance-only model's reasoning (ffmpeg encode + real API calls dominate, not family-specific code).
- **Status: assumed non-blocking, not verified, for any channel.**

## 16. Human-review burden

- **The single most understated cross-channel risk.** Full manual review of every render works at today's cadence (well under 1/day, one channel). At a hypothetical 9/day across 3 channels, full manual review of every video is categorically unsustainable without either (a) real rejection-rate data proving the gate is trustworthy unattended, or (b) a triage workflow that only escalates `requires_human_review=True` outputs. Neither exists.
- **Status: NOT MET for any channel — this gate does not get easier by adding channels, it gets three times harder.**

## 17. Publication spacing

- No spacing model exists for any channel, and a 3-channel system adds a NEW cross-channel dimension the Finance-only model didn't need to consider: whether videos from different channels publishing close together on the same platform/audience-adjacent surfaces creates its own saturation risk (distinct from same-channel spacing).
- **Status: NOT MET, and now has an additional cross-channel dimension not present in the single-channel model.**

## Summary

| Dimension | Status | Blocking? |
|---|---|---|
| Validated proof families (per channel) | Finance: 2/3. Tech/Luxury: 0/3. | **Yes — hardest gate, x3** |
| Reusable visual modules | 9 of 16 implemented; count isn't the bottleneck | No |
| Approved topic inventory | 180 scored, 0 approved | Yes, per channel |
| Cooldown windows (5 mechanisms) | Met — channel-parametrized already | **No — free upgrade from 1 to 3 channels** |
| CTA variation | Not met, any channel | Yes, trivial fix once content exists |
| Narrator pacing variation | Emerging, channel-independent | Minor |
| Footage diversity | Partial (Finance only) | Yes, per channel × family |
| Quality-gate rejection rate | No data, any channel | **Yes — need real data first** |
| Analytics completeness | Not built, any channel | **Yes — need dashboard first** |
| Production cost | Met, flat across all 18 cells | No |
| Render capacity | Unmeasured, assumed fine | Minor |
| Human-review burden | Full manual review only | **Yes — hardest to scale 3x** |
| Publication spacing | Not designed; now has a cross-channel dimension too | Yes |

**Bottom line:** the system is further from 9/day than it was from 3/day, not merely 3x further — human-review burden and per-channel validated-family count both compound multiplicatively, not additively, when going from 1 channel to 3. The cooldown infrastructure is the one area that transfers for free. Per this mission's own framing: the immediate goal is architectural breadth (one more validated family), not volume. No cadence increase, and no Tech/Luxury implementation, should follow from this document alone.
