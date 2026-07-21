# Manual Review — System Explanation Bank-Interest Pilot v1

**Full report:** `docs/v2/proof_engine/BANK_INTEREST_PILOT_CORRECTION_REPORT.md` (this file is the condensed, artifact-folder copy — see the report's "Round 2" section for full detail).

**Video ID:** `vid_02d8b9945693` · **Run:** [`v2_live_generation.yml` #29853047088](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29853047088) · **Classification: NOT READY**

(Round 1 video `vid_f83b187243e7`, run [#29788448158](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29788448158), remains referenced in the full report for history — this file reflects the current, round-2 state.)

## rendered_video.mp4 is intentionally NOT committed to this repository

**Reason:** it is a generated, reproducible artifact (~7MB), not source — committing binary video files to git history bloats the repository permanently with no meaningful diff value, and this repo has no LFS configured. This is a deliberate omission, not a silent one.

- **SHA-256 checksum:** `995dbaa2a50a21e572d495f7c3f0e6ba78b5a2a5112e069f9fc039be0621d198`
- **Durable local path (Windows, this review session):** `C:\Users\nkrum\AppData\Local\Temp\claude\C--Users-nkrum-OneDrive-Desktop-NDCHVISION-SFM-ELITE-SFM-ELITE\06a498a3-2318-475d-8796-c99d688129a8\scratchpad\bank_interest_final_correction\live-review-finance-29853047088\review_packages\vid_02d8b9945693\rendered_video.mp4` — note this is under Windows Temp and is not guaranteed to persist.
- **Already durable:** the source GitHub Actions run's own `live-review-finance-29853047088` artifact (30-day retention, private to the repo) at the run URL above — this is the actual durable copy today.
- **Recommended approved storage** for keeping render artifacts beyond the 30-day Actions retention window: a dedicated cloud object store (S3/GCS bucket or equivalent) with restricted repo-team access, keyed by video_id — not git, not this repo's working tree.

## Summary of findings (round 2 — after the final defect correction pass)

**Defect 2 (text-bearing footage): CONFIRMED FIXED.** The explanation beat now renders a designed graphic ("GROSS SPREAD ABOUT $490" → "MINUS OPERATING COSTS" → "MINUS LOAN LOSSES" → "NET PROFIT (LOWER)") with no external footage at all, confirmed via direct frame inspection. No footage search happens for this beat/topic anymore, so the prior visible-handwriting defect cannot recur here.

**Defect 1 (narration): substantially improved, not fully eliminated.** The confirmation render's actual generated script still contained a claim of the targeted shape — an anaphoric paraphrase ("the bank lends out roughly $9,000 **of that**," referring back to the deposit two sentences earlier) that the original pattern set didn't anticipate. This was caught during manual review and a fix was added (`extract_direct_transfer_claim_hits()`, commit `1b8a52e`), verified via unit tests, but **not validated by a further render** — this pass's scope was exactly one confirmation render.

**Also confirmed still working from round 1:** mechanism graphic, "GROSS INTEREST SPREAD" labeling, qualification narration, footage diversity, clean Quality Gate pass, clean brand close.

**Minor, out-of-scope observation:** a background atmospheric clip around t≈21s shows a partially-reflected office wall sign — not one of this pass's two targeted defects, flagged for future review only.

**Classification: NOT READY** — Defect 2 is resolved with high confidence. Defect 1 is meaningfully reduced (two independent paraphrase shapes now caught) but the underlying limitation — a pattern list can only ever cover phrasings someone thought to check for — means this cannot yet be claimed fully closed. See the full report's "Recommended before lock" section for next-step options.
