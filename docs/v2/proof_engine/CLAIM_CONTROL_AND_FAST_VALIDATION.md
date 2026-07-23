# Claim Control and Fast Validation

**Origin:** NDCH Proof Engine locked-claim-control mission (2026-07-21), triggered after two prior correction passes on `se_how_banks_make_money` each found a new LLM paraphrase evading an expanding prohibited-phrase pattern list (`canonical_evidence.py`'s `extract_prohibited_claim_hits`, then `extract_direct_transfer_claim_hits`, then a follow-up extension to the same function). Each individual fix was correct, but the shape of the problem was recurring: a blacklist can only ever cover phrasings someone thought to check for, and a generative model's paraphrase space is open-ended.

## The permanent rule

**Critical evidence claims must not depend on free-form LLM compliance or an expanding prohibited-phrase blacklist. They must use constrained or locked generation according to factual risk.**

This is not specific to banking, or to Finance, or to this one pilot. It is the general rule this mission establishes for every future Finance, Tech, and Luxury topic across every proof family.

## Claim-control levels

Every narration field in a script belongs to one of three levels, chosen by the factual risk of paraphrasing it:

| Level | Use for | Who writes it | Validation |
|---|---|---|---|
| **Free** | Hooks, transitions, pacing lines, attention resets, broad implications, closing language | The LLM, with normal editorial guidance | Defense-in-depth pattern checks only (see below) |
| **Constrained** *(reserved — no topic uses this yet)* | Claims where wording may vary but meaning must stay inside an approved boundary: decision comparisons, non-sensitive system descriptions, causal summaries, qualifications | The LLM, generating in its own words | Semantic validation against `required_concepts`/`prohibited_interpretations` after generation |
| **Locked** | Claims where paraphrasing can materially distort the truth: financial guarantees, gross-vs-net distinctions, sensitive causal claims, exact evidence relationships, high-risk explanatory mechanisms | Nobody — the exact text is fixed | Structural verbatim check only (`validate_locked_blocks_intact`) — the content is correct by construction, not by review |

The implementation lives in `youtube/v2/claim_control.py`. `ClaimBlock` carries `control_level`, and (for locked blocks) `text`; for constrained blocks (reserved) it would carry `required_concepts`/`prohibited_interpretations`/`allowed_variability`.

## Field-level script assembly

For a topic using claim control, the final narration is never generated as one free-form LLM call. It is assembled from an ordered list of fields, each independently controlled:

```
hook (free) → transition_to_mechanism (free) → locked_mechanism (locked)
→ transition_to_rate (free) → locked_rate_statement (locked)
→ transition_to_example (free) → locked_example (locked) → locked_qualification (locked)
→ implication (free) → brand_close (free)
```

`structured_fields_for_topic(topic_id)` returns this structure (or `None` for topics not using claim control — every existing topic before this mission keeps its original single-call generation path, completely unchanged). `assemble_structured_script()` builds the final text: locked blocks verbatim, free blocks from whatever the LLM produced (after fallback-filling any that came back empty or unparseable).

## Locked-block behavior

The LLM is never asked to write a locked block — `build_structured_generation_prompt()` shows the locked sentences to the model only as fixed context ("these are already finalized, write natural narration around them"), and asks for the free fields only, in a labeled format (`HOOK: ...`, `TRANSITION_TO_MECHANISM: ...`, etc.). `parse_structured_free_fields()` extracts them by label. A locked block's correctness is never re-verified against the evidence — it's guaranteed correct by construction, the same way a constant in code doesn't need a unit test proving it equals itself. `validate_locked_blocks_intact()` exists only to catch an *assembly* bug (a future refactor accidentally truncating or reordering blocks), not a content bug.

## Constrained-generation behavior (reserved)

No current topic needs Level 2. If one does in the future: the evidence contract's `required_concepts` name what the generated text must express (in the model's own words), `prohibited_interpretations` name what it must not imply, and a semantic validation pass — likely comparing extracted claims against `required_concepts` the same way `check_script_evidence_alignment` already compares numbers against `computed_results` — runs after generation, before the block is accepted.

## Deterministic fallback behavior

If free-field generation returns nothing parseable for a field (missing label, malformed response, LLM ignored instructions), `fill_missing_free_fields_with_fallback()` substitutes a fixed, pre-approved safe sentence for that field — never leaves it blank, never leaves the retry loop to simply try again indefinitely. This is per-field, not "abort the whole script": one missing field doesn't force the other five to be regenerated too.

## Validation order

For a claim-controlled topic, in `live_generation.py`'s generation loop:

1. Ask the LLM for the free fields only (`build_structured_generation_prompt`).
2. Parse the labeled response (`parse_structured_free_fields`).
3. Fill any missing/blank free fields with the deterministic fallback (`fill_missing_free_fields_with_fallback`).
4. Assemble the final script (`assemble_structured_script`) — locked blocks verbatim, free fields as generated/filled.
5. Structurally assert locked blocks are intact (`validate_locked_blocks_intact`) — a defensive check against an assembly bug, not a content check.
6. Run the existing evidence-alignment check (`check_script_evidence_alignment`, which itself now runs `extract_prohibited_claim_hits` and `extract_direct_transfer_claim_hits`) against the **whole assembled script** — this is **defense in depth**, not the primary control. It exists to catch a free field that itself smuggles a bad claim (e.g. a hook that states a direct-transfer relationship), which the locked-block guarantee does nothing to prevent since free fields are still LLM output.
7. If the assembled script somehow fails step 6 (should be rare — the highest-risk sentences are no longer LLM output), the existing bounded retry loop applies, same as any other topic.

## Legacy regex rules — kept as defense in depth only

`extract_prohibited_claim_hits()` and `extract_direct_transfer_claim_hits()` (`canonical_evidence.py`) remain in the codebase and remain wired into `check_script_evidence_alignment()`. They are **no longer the primary protection** for `se_how_banks_make_money`'s highest-risk claims — those are locked. They still matter for:
- catching a free field that smuggles a bad claim,
- protecting every *other* topic (compound_100mo_20yr, dc_rent_vs_buy_breakeven, and any future topic) that doesn't yet have claim control defined,
- catching anything the locked-block assembly itself might miss due to an assembly bug.

Do not keep expanding these patterns reactively as the primary strategy for a new topic's high-risk claims — if a new topic has a sentence where paraphrasing itself is the risk, give it a locked block instead of a new regex.

## Test tiers

Running the full ~900-test suite before every small script or preview change is wasteful. Three tiers:

| Tier | Run for | Contents | Actual timing (this mission) |
|---|---|---|---|
| **Fast gate** | Script and topic-level changes | `test_claim_control.py`, `test_canonical_evidence.py`, `test_banking_script_stress.py` | 113 tests in 0.27s |
| **Integration gate** | Before final rendering | `TestSystemExplanationPilot` (test_live_generation.py) + storyboard generation + low-res preview generation | 4 tests in ~3.3 min; storyboard 13.7s (well inside its 2-min target); low-res preview **37.2 min** (real local ffmpeg/moviepy compositing of 6 scenes + gTTS synthesis — well over the 5-10 min target on this machine's hardware; the mission's target assumed faster local compute than this environment provides, but the PROCESS itself completed successfully and produced correct, inspectable output, which is what the gate is actually checking for) |
| **Full regression** | Before final commit, before a PR classification change, after shared-engine modifications, before merge | `pytest tests/v2/` in full | ~1-2h (real ffmpeg-heavy suite; timing varies with environment — this has ranged 35min-2h06m across this session's many runs) |

**Honest note on the low-res preview's timing:** it missed its own target by roughly 4-7x. This is a real, reportable finding, not something to quietly round away. The target assumed local hardware fast enough to composite 6 scenes plus synthesize speech in under 10 minutes; this development machine's ffmpeg/moviepy throughput is evidently slower than that assumption (consistent with this session's full-suite runs also taking far longer than a typical CI runner). The preview still fulfilled its actual PURPOSE — catching pacing/caption/sync issues before spending real render cost — it just took longer than hoped to get there.

**Update (reviewability/fast-preview/transformer-validation mission, 2026-07-22):** root-caused and fixed. The 37.2-minute runtime was never a hardware-speed problem — it was rendering at native full 1080x1920@30fps and downscaling the *output file* afterward, the most expensive possible way to get a small preview. `compositor.py`'s `render_scene_aware_video()` always accepted `width`/`height`/`fps`; the fix was threading them through `generate_live_video()`'s one call site (`youtube/v2/live_generation.py`) and rendering natively small. Result: **318.5s (5.3 min)**, a ~7x speedup, within target. Full stage-level profiling, the fix, and the new `scripts/run_fast_lowres_preview.py` are documented in `docs/v2/performance/FAST_PREVIEW_PROFILE.md`; the formal three-tier test commands live in `docs/v2/performance/TEST_TIERS.md`.

Full regression is run **once** per mission pass, after fast and integration gates both pass — not before every iteration.

## Preview-first workflow

1. **Script-only stress test** (`scripts/run_banking_script_stress_test.py`) — 25 deterministic script variants, no LLM calls, no voice, no footage, no rendering. Validates assembly + locked-block integrity + evidence alignment + prohibited-claim detection at effectively zero cost and sub-second runtime.
2. **Static storyboard** (`scripts/run_banking_storyboard.py`) — renders the fully-revealed final frame of every graphic scene at short duration/low fps. No premium voice, no footage retrieval. Confirms scene logic, text hierarchy, and caption-safe-zone clearance visually before spending anything on audio or a full render.
3. **Low-resolution preview** (`scripts/run_banking_lowres_preview.py`) — runs the real pipeline (real compositor, real graphics, real gTTS-synthesized audio) with fake/free script and footage providers, downscaled to ~360x640 for storage. Confirms pacing, caption timing, and audio sync before spending anything on ElevenLabs or full-resolution rendering.
4. **One final confirmation render** — only after all of the above pass, triggered via the real GH Actions workflow with real (paid) providers.

Render late. Preview cheaply. Build the control once, reuse it across topics.
