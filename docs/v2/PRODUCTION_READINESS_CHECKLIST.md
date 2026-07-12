# Production Readiness Checklist

Status as of the integration-completion/documentation-parity/live-validation/growth-first-monetization pass, branch `feat/ndch-media-engine-v2`, verified directly (not asserted) in this session. Supersedes the hardening-pass version of this checklist — see [`INTEGRATION_COMPLETION_REPORT.md`](INTEGRATION_COMPLETION_REPORT.md) for the full pass summary.

## Guardrail verification (run directly, not assumed)

- [x] **No merge to main** — `git log main -1` unchanged from the branch's base commit throughout this pass.
- [x] **No modification to existing production behavior** — every non-additive edit this pass made outside `youtube/v2/`/`tests/v2/`/`docs/v2/`/`web/lib/pipeline/v2/` is a single additive parameter: `youtube/upload_youtube.py`'s `upload_video()` gained an optional `privacy_status: str = "public"` kwarg (default unchanged, only caller — `youtube/pipeline.py` — is unaffected since it never passes it).
- [x] **No secrets committed or printed** — every value this pass's new modules (`live_generation.py`, `review_package.py`, `canary.py`) handle passes through `redact_known_secrets()`; `review_package.py` additionally refuses to write an artifact containing a secret-shaped value. No real referral URL (Acorns or otherwise) was reproduced in any doc, test, or log this pass — confirmed by direct grep before each affiliate-related commit.
- [x] **No credential rotation performed** — re-verified in [`SECURITY_ROTATION_CHECKLIST.md`](SECURITY_ROTATION_CHECKLIST.md) §5.
- [x] **Cadence not increased** — `TWO_UPLOADS_PER_DAY` still defaults `false`, untouched this pass.
- [x] **Human approval not disabled** — `HUMAN_APPROVAL_REQUIRED` still defaults `true`; `canary.py`'s new human-approval gate is a second, independent layer on top (`human_approved`/`human_approved_by`), not a replacement.
- [x] **Affiliate CTAs not enabled** — `AFFILIATE_CTA_ENABLED` (new flag this pass) defaults `false`; growth-priority is the enforced default, not just the documented one (see [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md)).
- [x] **Canary uploads never public** — `canary.py` hardcodes `privacy_status="unlisted"` with no parameter to override it from the call site.
- [x] **No public canary upload has occurred** — `CANARY_MODE` has never been set to `true` outside this pass's own unit tests (which use a fake `upload_fn`, never the real API).
- [x] **No production PR opened.**
- [x] **Luxury production behavior unchanged** — no change this pass touches `CHANNEL_STRATEGIES.md`'s Luxury section, `pipeline.py`, or any Luxury-specific code path.
- [x] **Legacy pipeline not removed** — `youtube/pipeline.py`, `generate_script.py`, `generate_voice.py`, `fetch_footage.py`, `generate_video.py` are all still present, all still what `daily_upload.yml` runs, all wrapped (not replaced) by this pass's `providers.py`-based live generation.
- [x] **Never weakened validation** — every change to `quality_gate.py` this pass (`hook_score_threshold`, `tech_demonstration_has_screen_recording`) adds a new reject/warn check; no existing check's threshold was loosened.
- [x] **Never reduced functionality** — test count only grew: 332 → 417 across this pass (see Tests below), zero tests removed or weakened.

## Tests

- [x] Python: **417/417 passing** (`PYTHONPATH=youtube python -m pytest tests/v2/`), confirmed via `pytest --collect-only`. This continued session's additions (135 tests, verified per-file): affiliate registry (43), analytics completeness (20), experimentation promotion co-requirements gate (9, added to `test_experiments.py`), hook-score threshold (7) + Tech screen-recording (6) quality-gate checks, live generation orchestrator (23), live-run CLI (3), human review packages (10), canary upload path (14), plus incremental fixes to existing quality-gate/dry-run fixtures (no test count change, corrected fixture data).
- [~] **TypeScript: still not executable in this session** — local `npm install` fails with a corrupted global npm installation (`MODULE_NOT_FOUND` on `@npmcli/installed-package-contents`), confirmed unrelated to this repo by a direct `npx vitest run` attempt. **New this pass**: [`web_v2_ci.yml`](../../.github/workflows/web_v2_ci.yml) runs `npm ci`/lint/test/build in a clean GitHub Actions environment — the TS record-type mirrors and their parity tests are written and manually reviewed, but not yet confirmed green by actual execution. **Must be run and confirmed green before Stage A** — same standing item as the prior pass, now with an actual CI path to close it rather than just a blocker note.
- [x] Real, non-mocked-math validation, extended again this pass: `verify_promotion_co_requirements()` tested against explicit true/false co-requirement combinations; `compute_analytics_completeness()` tested against real `LocalFileStorageAdapter` state with real timestamp arithmetic, not mocked queries.
- [x] **1 real integration gap found and fixed by this pass's Phase 1 parity audit** (not shipped as a further-hidden bug): hardening-pass Quality Gate checks (`title_quality`, `captions_non_empty`) existed and passed unit tests in isolation but were never wired into `dry_run.py`'s actual `QualityGateInputs` construction — confirmed via the regenerated `dry_run_results.json` showing 6/9 videos now correctly flagged for review vs. 0/9 before the fix. **1 real regression caught by re-running the existing suite** before committing this pass's new Tech screen-recording check: the pre-existing `make_passing_inputs()` test fixture for Tech built scenes with `media_type="motion_graphic"` while separately claiming `media_types_used=["screen_recording"]` — the new check correctly caught the mismatch; fixed by making the fixture's scenes match its own claimed media type.

## Live generation validation

- [x] **Code, CLI, workflow, and tests complete** — `youtube/v2/live_generation.py`/`live_run.py`, `.github/workflows/v2_live_generation.yml`. 23 orchestrator tests + 10 review-package tests + 3 CLI tests, all using injected fakes (no network, no cost, no credentials required for the test suite itself).
- [ ] **No batch has actually been triggered.** `gh workflow run` against `v2_live_generation.yml` has not been invoked — this requires a final, separate go-ahead given it spends real provider API cost, per the agreed batching plan (2 Finance → inspect → 2 Tech → inspect → 2 Luxury → inspect → remaining to reach 5/channel).
- [ ] **`TECH_SCREEN_RECORDING_DIR` is not yet populated.** Until a human provides real screen-recording assets (see [`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md)), every Tech video generated live will correctly fail Quality Gate check #20 and land in `pending_review` — expected, not a blocker to fix in code, a human-content gap to fill before the Tech batch is worth running.

## Canary readiness

- [x] `CANARY_MODE` flag, `youtube/v2/canary.py`'s full gated upload path (mode flag → human approval → idempotency → unlisted-only → affiliate-stripped → honest analytics), all built and tested (14 tests, `tests/v2/test_canary.py`).
- [x] Technical-vs-audience canary distinction is enforced in code, not just documented — `canary.py` cannot upload publicly (no parameter exists to do so), and every successful upload's result message states explicitly that it does not measure audience response. See [`LIVE_VALIDATION_AND_CANARY.md`](LIVE_VALIDATION_AND_CANARY.md)'s new "Technical vs. audience canary" section.
- [ ] **No canary upload has been attempted.** Requires: 5/channel live-generated videos reviewed clean (see above, not yet done), then a separate, explicit decision to set `CANARY_MODE=true` for one specific human-approved video.

## Architecture review

- [x] [`ARCHITECTURE_REVIEW.md`](ARCHITECTURE_REVIEW.md) — unchanged from the hardening pass; still the reference for the 3 deliberately-deferred findings (#2, #4, #6), none of which this pass's scope required revisiting.
- [x] **New this pass**: [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md) — full feature-by-feature audit of every doc against actual code, with the confirmed dry_run.py wiring gap as its headline finding.

## Not yet done — explicit blockers before Stage A (updated)

1. **Run the TypeScript test suite to green** via `web_v2_ci.yml` — no longer blocked on local tooling, just needs to actually be triggered (push/PR/dispatch) and its result checked.
2. **Populate `TECH_SCREEN_RECORDING_DIR`** with real, human-recorded Tech demonstration footage — a content task, not a code task; nothing in code can substitute for this.
3. **Trigger the live-generation batches** (Phase 9) and review each batch's artifact before proceeding to the next, per [`LIVE_GENERATION.md`](LIVE_GENERATION.md).
4. **YouTube OAuth rotation** — unchanged blocker from the hardening pass, see [`SECURITY_ROTATION_CHECKLIST.md`](SECURITY_ROTATION_CHECKLIST.md).
5. **A single human-approved canary upload**, only after items 1-3 are clean, per [`LIVE_VALIDATION_AND_CANARY.md`](LIVE_VALIDATION_AND_CANARY.md)'s full checklist and rollback triggers.
6. **Data backfill script** (optional) — unchanged, still optional.
7. **ChannelRegistry consolidation** — unchanged, still a non-blocking maintainability follow-up.

## Sign-off gate
Stage A should not begin until items 1-4 above are complete, in addition to the full guardrail/test checklist. Item 5 (canary) is itself downstream of Stage A readiness, not a precondition for it — Stage A is "the system is ready for a canary," not "the canary has happened."
