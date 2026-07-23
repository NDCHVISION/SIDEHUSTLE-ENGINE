# NDCH Finance — Cadence Capacity Model (Phase 4)

**Purpose:** define the minimum production readiness required before Finance can respons­ibly attempt 3 videos/day, and evaluate current readiness against each dimension the mission specifies. This document does **not** authorize an increase in cadence — cadence remains at whatever it is today until a human decides to raise it.

**Governing rule, stated explicitly because it constrains every number below:**
> Three videos per day is a **maximum capacity**, not a mandatory quota. If only one or two videos clear the Quality Gate on a given day, publish fewer. The engine must be permitted to refuse the third slot. No dimension in this document should be read as "must hit 3/day" — each is a ceiling the system may not exceed, not a floor it must reach.

---

## 1. Number of validated proof families

**Current: 1 (Calculation).** After Phase 6 of this mission: 2 (Calculation + Decision Comparison).

**Readiness threshold for 3/day:** 3 validated families minimum. Rationale: with only 1-2 families, three videos published on the same day would necessarily repeat a proof family, directly undermining the mission's "variety, not repetition" requirement. This is the single hardest gate — it cannot be worked around by tuning cooldowns or topic inventory size.

**Current status: NOT MET.** (1 of 3 required; 2 of 3 after this mission's pilot.)

## 2. Number of reusable visual modules

**Current: 3 implemented family-agnostic modules** (Payoff Card, Attention-Reset Scene, Brand-Close Scene) **+ 1 family-specific module set implemented for Calculation** (Equation Reveal). After Phase 6: **+3 modules for Decision Comparison** (Comparison Panel, Cumulative Cost Line, Break-Even Marker) — see `youtube/v2/templates/finance_proof_architecture.py`.

**Readiness threshold for 3/day:** at minimum, every validated family needs its full module set built (not partially). 2 validated families × ~3-5 modules each is sufficient variety; module *count* is not the bottleneck once a family is validated — family *count* is.

**Current status: on track**, gated by families above, not by module count itself.

## 3. Approved topic inventory

**Current: 60 candidate topics scored** (`FINANCE_TOPIC_INVENTORY.md`), **0 yet promoted to "approved for production."** Approval requires a human to review a topic's stated assumptions before it is scripted — the inventory is a candidate list, not a green light.

**Readiness threshold for 3/day:** at minimum ~15-20 approved topics per active family, so that the 21-day topic-cooldown window (`DEFAULT_COOLDOWN_DAYS` in `topics.py`) doesn't force repetition within a single publishing cycle. At 3/day sustained, a family used once every 3 days burns through a 10-topic bench in one month — 60 topics across 2 active families is not yet enough for indefinite 3/day; it is enough for the controlled pilot cadence this mission actually calls for.

**Current status: NOT MET for indefinite 3/day; sufficient for the pilot.**

## 4. Topic cooldown windows

**Existing mechanism (real code, not proposed):** `check_topic_cooldown()` in `topics.py` — default `cooldown_days=21`. Exact topic reuse within 21 days is blocked outright; same-cluster reuse within 21 days is allowed only if `recent_topic_similarity < 7.0`.

**Readiness assessment:** the mechanism exists and is channel-agnostic already (`StorageAdapter.get_recent_topics(channel, cluster, days)`), so it requires zero new code to apply to Decision Comparison or any future family. **Status: MET (infrastructure ready).**

## 5. Hook cooldown windows

**Existing mechanism:** `check_hook_cooldown()` — default `cooldown_days=14`. Same readiness note as topic cooldown: infrastructure-complete, no new family-specific code required. **Status: MET.**

## 6. Asset cooldown windows

**Existing mechanism (locked, per `FINANCE_MASTER_TEMPLATE_V1.md` §10):** background footage asset — max 2 reuses within 30 days, enforced via `AssetRecord.record_reuse` in the asset cache. **Status: MET**, and family-agnostic (applies identically to Decision Comparison's licensed-stock attention-reset/explanation scenes).

## 7. Scene-sequence cooldowns

**Existing mechanism:** "never reuse an identical scene sequence" is a stated rule in §10; the same-file-across-scenes tolerance (max 2 scenes per file per video, 3+ triggers `background_asset_repetition` warn) is enforced in `quality_gate.py`. **Status: MET at the single-video level.** No cross-video scene-*sequence*-fingerprint check exists yet (only per-asset cooldowns) — this is a real gap, but a minor one at pilot cadence (1 video/day or less); worth building before sustained 3/day.

## 8. Graphic-template cooldowns

**Rule (§10, already written):** reuse of a graphic template *across topics within a content mode* is expected and correct — the template's whole purpose is reuse. Reuse of the *exact same numbers/topic* is not allowed (that's the topic cooldown's job). **Status: MET** — this is a "no new cooldown" case; the graphic template is designed to reuse, so nothing needs to gate it beyond topic-level cooldown.

## 9. CTA variation

**Current: one CTA family** ("Follow NDCH Finance for the systems behind money and wealth," optional and only spoken when it fits). **Readiness threshold for 3/day:** at least 2-3 CTA phrasings in rotation so 3 same-day uploads don't end on an identical line. **Status: NOT MET** — trivial to fix (a short list + rotation), but not yet done, and out of scope for this mission's stop point.

## 10. Narrator pacing variation

**Current: single pacing profile** (established by the locked Calculation template's timing constants — `FINAL_STAGE_HOLD_FRACTION`, `FADE_FRACTION`, etc.). **Readiness threshold for 3/day:** each proof family's scene grammar naturally varies pacing (Decision Comparison's 7-beat grammar already differs in rhythm from Calculation's), so pacing variation is expected to emerge from family variety rather than needing a separate mechanism. **Status: emerging, not yet measured** — no test currently asserts that two families produce measurably different pacing profiles.

## 11. Footage diversity

**Current: text-agnostic query pools exist for Calculation's reset/explanation scenes** (`_RESET_EXPLANATION_QUERIES`, `FINANCE_GROWTH_EXCLUDED_TERMS` in `visual_director.py`). **Readiness threshold for 3/day:** each new family needs its own query pool (Decision Comparison's attention-reset scene cannot reuse Calculation's exact query pool without risking the 30-day asset cooldown being hit sooner as volume rises). **Status: PARTIAL** — Phase 6 must add a Decision-Comparison-appropriate query pool; not yet done.

## 12. Quality-gate rejection rate

**Current: no rejection-rate data exists** — the Quality Gate (`quality_gate.py`, 25 checks) has been run against exactly one validated family's pilots, all manually iterated to a pass, so there is no organic rejection-rate signal yet (a hand-corrected pilot doesn't tell you the rejection rate of an unattended pipeline).

**Readiness threshold for 3/day:** the mission requires "analytics completeness" on rejection rate, meaning at minimum: rejection rate must be *measured* (not assumed zero) across enough real unattended runs (suggest ≥20 attempts per family) before cadence expansion, and a rejection rate high enough to threaten the daily 3-video ceiling must be an accepted, expected outcome — not a bug to suppress. **Status: NOT MET (no data yet)** — this is intentionally deferred past this mission's stop point; the pilot in Phase 6 produces exactly one manually-reviewed render, which is evidence toward family validity, not toward unattended rejection-rate statistics.

## 13. Analytics completeness

**Current: no analytics pipeline reviewed as part of this mission** — the mission's Analytics and Learning section (proof family, topic cluster, hook family, visual module, scene grammar, duration, first-frame type, caption density, footage-to-graphic ratio, CTA, publication slot, shown-in-feed, viewed-vs-swiped, avg % viewed, completion, shares, subscribers, returning viewers, cost per accepted video, rejection rate) describes a **target dashboard**, not something this mission built.

**Status: NOT MET / out of scope for this mission** — flagged as a hard prerequisite before any cadence increase, since "learning which proof families and visual modules work" is impossible without this data existing.

## 14. Production cost

**Current: ~$0.05-0.07 per video** (ElevenLabs narration + footage licensing calls), consistent across all families per `FINANCE_FORMAT_COMPARISON.md` — proof-family choice does not change unit economics; the compositor/render pipeline dominates cost identically regardless of family.

**Readiness threshold for 3/day:** 3/day × 6 channels-worth of days ≈ well under $10/day at current per-video cost — cost is not a blocking constraint for 3/day once other gates clear. **Status: MET (not a bottleneck).**

## 15. Render capacity

**Current: unmeasured in this mission** — render time is dominated by ffmpeg encode + real API calls (ElevenLabs, footage licensing), not by which family's Python drawing code runs, per the Phase 1 comparison's grounding facts. No load test at 3/day has been run.

**Status: assumed non-blocking, not verified** — should be measured with real render-time logging once Phase 6's pilot renders, before any cadence claim is made.

## 16. Human-review burden

**Current: full manual review of every render** (the explicit practice for every pilot this session, including the one about to be produced in Phase 6). At 3/day, full manual review of every video is not sustainable indefinitely — it works at the current cadence (well under 1/day) precisely because volume is low.

**Readiness threshold for 3/day:** either (a) human review shifts to spot-checking + full review only for `requires_human_review=True` gate outputs, or (b) rejection-rate data (item 12) proves the gate catches enough on its own that spot-checking is safe. **Status: NOT MET** — this is the most understated blocker in the whole model; do not treat "quality gate passed" as equivalent to "no human needed" until rejection-rate data exists.

## 17. Publication spacing

**Current: no spacing model exists** — publication timing has not been addressed by any prior mission in this codebase.

**Readiness threshold for 3/day:** videos should not publish back-to-back within a short window (feed-saturation risk for a single channel's subscribers); a minimum spacing (e.g., real-world-plausible hours apart, not exact) should exist before 3/day is attempted. **Status: NOT MET / not designed** — flagged, not built, out of scope for this mission.

---

## Summary Table

| Dimension | Status | Blocking for 3/day? |
|---|---|---|
| Validated proof families | 1→2 (need 3) | **Yes — hardest gate** |
| Reusable visual modules | On track | No (follows from families) |
| Approved topic inventory | 60 scored, 0 approved | Yes (need per-family approval workflow) |
| Topic cooldown | Met (infra exists) | No |
| Hook cooldown | Met (infra exists) | No |
| Asset cooldown | Met (locked rule) | No |
| Scene-sequence cooldown | Partial (per-video only) | Minor |
| Graphic-template cooldown | Met (reuse-by-design) | No |
| CTA variation | Not met (1 CTA) | Yes, but trivial fix |
| Narrator pacing variation | Emerging, unmeasured | Minor |
| Footage diversity | Partial (1 family has a pool) | Yes, per-family |
| Quality-gate rejection rate | No data | **Yes — need real data first** |
| Analytics completeness | Not built | **Yes — need dashboard first** |
| Production cost | Met, not a bottleneck | No |
| Render capacity | Unmeasured, assumed fine | Minor |
| Human-review burden | Full manual review only | **Yes — most understated risk** |
| Publication spacing | Not designed | Yes |

**Bottom line:** the system is not ready for 3/day, and this mission does not attempt to make it ready. It reduces the "validated proof families" gate from 1 toward 3 (this mission's pilot gets it to 2) and leaves every other gate honestly marked. Per the mission's own framing: *the immediate objective is not three videos per day — it is proving Finance can produce a second, genuinely different class of excellent video.* Controlled cadence expansion should only be revisited once **3 or more proof families are validated**, at which point items 9, 11, 12, 13, 16, and 17 above become the actual remaining checklist.
