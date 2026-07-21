# NDCH Proof Engine — Bank-Interest Pilot Correction Report

**Pilot:** System Explanation family, topic `se_how_banks_make_money` (finance channel)
**Branch:** `review/ndch-proof-engine-system-explanation-bank-interest`
**Commit:** `748d6e0` (correction implementation)
**Workflow run:** [`v2_live_generation.yml` #29788448158](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29788448158) — `channel=finance count=1 topic_id=se_how_banks_make_money`
**Test results:** 870 passed, 1 failed (full `tests/v2/` suite) — the single failure (`TestMotionGraphicToStockSubstitutionRequiresReview::test_failed_proof_scene_fulfillment_forces_pending_review_upload_status`) confirmed flaky/unrelated: uses a fully mocked footage-search function, never exercises any code this mission touched, and passed cleanly in isolation.
**Lint / type-check:** No Python linter (ruff/flake8) or type-checker (mypy) is configured anywhere in this repo — the only configured lint/test CI (`web_v2_ci.yml`) covers the separate TypeScript `web/` project, unrelated to these Python changes. `python -m py_compile` was run against every changed file as the closest honest substitute — clean, no syntax errors.
**Video ID:** `vid_f83b187243e7` — **upload_status: pending_review**

---

## What the correction fixed (confirmed via real frame inspection)

1. **The corrected mechanism graphic works exactly as designed.** The proof beat now reads "DEPOSITS + OTHER FUNDING" → "BANK FUNDING POOL" → "LOANS, UNDER RISK + REGULATORY LIMITS" → "PAYS 0.5% / CHARGES 6%" — no dollar figures, no direct-transfer implication, explicitly signaling a constrained system. This is a real, visible improvement over the prior "$10,000 DEPOSITED → BANK LENDS $9,000" chain.
2. **The payoff graphic uses the required "GROSS INTEREST SPREAD" label**, never "the bank keeps" — confirmed at the final frame ("GROSS INTEREST SPREAD ABOUT $490"), holding well past 1.5s per the existing final-stage-hold design.
3. **The required qualification narration is present**: "Banks face operating costs, ... and potential loan losses," and the script explicitly states "But this isn't pure profit."
4. **Footage diversity is visibly better for the hook and proof beats.** The hook now uses a light-through-blinds shot (not the clock); the proof beat uses a hallway/office scene with a person carrying a box (not the clock either). Neither of the two most-repeated clips from the original render reappear here.
5. **Quality Gate passes cleanly** (0 failed checks, the same pre-existing borderline `hook_score_threshold` warning), and `script_evidence_alignment`/`cross_modal_alignment` both report `passed: true`.
6. **Brand close is clean** — "NDCH Finance / the systems behind money and wealth," no caption competing, no abrupt ending.

## Two real, confirmed defects survived this correction

**1. The narration still softly implies a near-direct deposit-to-loan transfer.** The actual generated script says: *"When you deposit $10,000, the bank typically lends out about $9,000."* This is materially better than the original ("the bank lends $9,000... the bank keeps $490") — "typically" is a real hedge, and the surrounding sentences correctly frame the gross-vs-net distinction — but it is still the same *shape* of claim the mission exists to eliminate: pairing a specific deposit figure directly with a specific loan figure in one sentence, absent the funding-pool/constrained-system framing that the corrected *graphic* now carries. It passed `check_script_evidence_alignment` because that check's `prohibited_claims` enforcement (real gap fixed this same mission — see `extract_prohibited_claim_hits()`) only matches the exact phrasings I anticipated ("every $10,000 deposit directly becomes a $9,000 loan," "the bank takes your exact deposit and lends 90% of it") — it has no way to catch an LLM's own natural paraphrase of the same underlying pattern. A substring/exact-phrase list can only ever cover phrasings someone thought to enumerate in advance.

**2. The "explanation" beat's footage shows genuinely visible, readable English handwriting** — a flat-lay of notebooks including a planner reading "WORK / WORK / WORK" and a small notebook reading "1. Sleep!!! 2. Eat 3. Relax 4. SPA 5. Sleep." This is a real, confirmed text-agnostic-visual violation (rule #9 and #7 of this mission's own validation checklist), the same class of defect this whole Proof Engine effort has hit twice before (confirmed Arabic writing, then multi-language calendar labels) — despite querying for "blank notebook planner flat lay" / "minimalist calendar planning overhead" (queries chosen specifically to avoid this), the actual Pexels/Pixabay result returned for this render was a filled-in planner, and `footage_text_agnostic_visual`'s automated edge-density heuristic (non-OCR, by design) did not flag it. This is not a regression from this mission's changes — the query pool and the screening heuristic both pre-date this pass — but it is a real, currently-unresolved gap in the existing system that this render happened to surface.

## Classification

**NOT READY.** The architectural correction (mechanism graphic, gross-spread labeling, qualification narration, footage-pool/shuffle diversity fix) is real and confirmed working. But this specific render still (1) narrates a softened version of the exact claim this mission exists to eliminate, and (2) shows genuinely visible third-party handwriting in stock footage. Per this mission's own instruction — "Do not classify it as locked unless both factual precision and visual execution pass" — neither fully passes here, so this cannot be called PUBLISHABLE PILOT or SYSTEM_EXPLANATION_V1_LOCK_CANDIDATE, even though the underlying correction work is real and substantial.

## Recommended next steps (not implemented this pass — mission scope was exactly one corrected render)

1. **Narration:** add a regex/pattern-based detector (not just exact-phrase matching) for "deposit $X ... bank lend[s] ... $Y" co-occurrence patterns, and/or add an explicit negative example to the script-generation guidance showing the LLM the exact wrong shape to avoid, not just the exact wrong words.
2. **Footage:** either add OCR-based text detection (the existing heuristic is deliberately non-OCR and edge-density-based, which this case shows is insufficient for filled-in planner content) as a stricter gate for the "explanation" beat specifically, or maintain a manually-vetted footage allowlist for queries in this pool given how often "blank"/"minimalist" query framing still returns filled-in results in practice.
