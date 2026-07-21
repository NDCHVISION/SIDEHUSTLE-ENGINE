# Manual Review — System Explanation Bank-Interest Pilot v1

**Full report:** `docs/v2/proof_engine/BANK_INTEREST_PILOT_CORRECTION_REPORT.md` (this file is the condensed, artifact-folder copy).

**Video ID:** `vid_f83b187243e7` · **Run:** [`v2_live_generation.yml` #29788448158](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29788448158) · **Classification: NOT READY**

## rendered_video.mp4 is intentionally NOT committed to this repository

**Reason:** it is a generated, reproducible artifact (7.5MB), not source — committing binary video files to git history bloats the repository permanently with no meaningful diff value, and this repo has no LFS configured. This is a deliberate omission, not a silent one.

- **SHA-256 checksum:** `11ebe53da35b71aba0e2b409956dd6c9638bed332ba71c6bd492a00e4a80f7d7`
- **Durable local path (Windows, this review session):** `C:\Users\nkrum\AppData\Local\Temp\claude\C--Users-nkrum-OneDrive-Desktop-NDCHVISION-SFM-ELITE-SFM-ELITE\06a498a3-2318-475d-8796-c99d688129a8\scratchpad\bank_interest_correction\live-review-finance-29788448158\review_packages\vid_f83b187243e7\rendered_video.mp4` — note this is under Windows Temp and is not guaranteed to persist.
- **Already durable:** the source GitHub Actions run's own `live-review-finance-29788448158` artifact (30-day retention, private to the repo) at the run URL above — this is the actual durable copy today.
- **Recommended approved storage** for keeping render artifacts beyond the 30-day Actions retention window: a dedicated cloud object store (S3/GCS bucket or equivalent) with restricted repo-team access, keyed by video_id — not git, not this repo's working tree.

## Summary of findings

**Real, confirmed improvements:**
- Corrected mechanism graphic (funding pool + risk/regulatory constraints, no direct-transfer implication)
- Correct "GROSS INTEREST SPREAD" labeling on the payoff graphic
- Required not-pure-profit qualification present in narration
- Visibly more varied footage in hook/proof beats (no clock-face repetition from the prior render)
- Quality Gate passes cleanly; cross-modal and script-evidence alignment both `passed: true`

**Two real, confirmed defects (see full report for detail):**
1. Generated narration: *"When you deposit $10,000, the bank typically lends out about $9,000"* — softened but still the same claim shape this mission targets to eliminate. The exact-phrase `prohibited_claims` check (a real gap this same mission fixed — see `extract_prohibited_claim_hits()`) cannot catch an LLM's own paraphrase of a pattern, only phrasings enumerated in advance.
2. The explanation beat's stock footage shows genuinely visible handwritten English text ("WORK WORK WORK", "Sleep!!! Eat Relax SPA Sleep") — a real text-agnostic-visual violation the existing non-OCR edge-density heuristic did not catch.

**Classification: NOT READY** — per this mission's own rule, cannot be called locked or even publishable while both of these remain unresolved, despite the real architectural correction underneath being sound.
