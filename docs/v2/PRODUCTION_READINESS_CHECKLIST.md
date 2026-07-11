# Production Readiness Checklist

Status as of this branch (original V2 build + hardening pass), verified directly (not asserted) in this session.

## Guardrail verification (run directly, not assumed)

- [x] **No merge to main** — `git log main -1` = `b45c0664...`, unchanged from the branch's base commit, still true after the hardening pass.
- [x] **No modification to existing production code** — every file touched by the hardening pass (`git diff <original-build-tip> HEAD --name-status`) is within `youtube/v2/`, `tests/v2/`, or `docs/v2/`. Nothing in `youtube/pipeline.py`, `generate_script.py`, `generate_voice.py`, `fetch_footage.py`, `ab_test.py`, `upload_youtube.py`, `.github/workflows/*.yml` (other than the new, separate `v2_dry_run.yml`), or any file outside the v2 scope was touched.
- [x] **No secrets committed** — re-scanned the full `main`-to-`HEAD` diff for OpenAI/Google/Slack key-shape patterns after the hardening pass; zero matches.
- [x] **No credential rotation performed.**
- [x] **Cadence not increased** — `TWO_UPLOADS_PER_DAY` still defaults `false` (unchanged, still tested).
- [x] **Human approval not disabled** — `HUMAN_APPROVAL_REQUIRED` still defaults `true` (unchanged, still tested).
- [x] **No production PR opened.**
- [x] **No channel-scoring cross-contamination** — the hardening pass's statistics work (`compute_effect_size`, `bootstrap_confidence_interval`) preserves the same per-channel-only comparison discipline as the original build; validated with the same real-shaped audit data.
- [x] **Luxury not overhauled** — no hardening-pass change touches `CHANNEL_STRATEGIES.md`'s Luxury section or singles it out for stricter treatment than Finance/Tech.
- [x] **Never weakened validation** — every hardening-pass change to `quality_gate.py` and `experiments.py` makes acceptance *harder*, not easier (3 new reject-severity checks; promotion now requires effect size in addition to significance, not instead of it).
- [x] **Never reduced functionality** — confirmed by test count: 189 pre-hardening tests all still pass, unmodified, after every hardening change.

## Tests

- [x] Python: **272/272 passing** (`python -m pytest tests/v2/`) — 189 from the original build (all still passing unmodified) + 83 new from the hardening pass (schema/lineage/migration, topic-similarity/hash-validation/jitter, effect-size/bootstrap statistics, quality-gate hardening, idempotent-upload lifecycle).
- [ ] **TypeScript: still not executable in this session** (18 original test cases; no new TS was added in the hardening pass since the hardening scope was Python-side per the mission's phases). Same blocker as before: broken global npm on this machine, confirmed unrelated to this repo. **Still must be run and confirmed green before Stage A.**
- [x] Real, non-mocked-math validation, extended in the hardening pass: `compound_growth()`/`loan_payment()` (original build) plus effect-size/bootstrap-CI computed against real-shaped distributions and cross-checked with a deterministic seeded RNG (`test_experiments_hardening.py`).
- [x] **3 real bugs found and fixed by tests during the hardening pass itself** (not shipped): a media-type sort order bug (original build, already documented), a zero-variance statistics edge case (original build, already documented), and — new in this pass — a quality-gate backward-compatibility regression where the first draft of the captions check would have failed every pre-existing test fixture; caught immediately by running the existing suite before writing new tests, and fixed before commit.

## Dry-run validation

- [x] Unchanged from the original build: 3 Finance + 3 Tech + 3 Luxury videos, all passing. Re-ran after the full hardening pass to confirm no regression — still 9/9 passing (`tests/v2/test_dry_run.py`).

## Architecture review

- [x] [`ARCHITECTURE_REVIEW.md`](ARCHITECTURE_REVIEW.md) — critical re-read of the full pre-hardening implementation, naming 9 real weaknesses. 6 fixed in this pass (findings #1, #3, #5, #7, #8, #9); 3 deliberately deferred with a named, sized follow-up and the specific measurement that would justify building it (#2 channel-config consolidation, #4 duplicate-detection indexing, #6 storage pagination) — not silently ignored, not spec-time speculative rewrites.

## Not yet done — explicit blockers before Stage A (updated)

1. **Run the TypeScript test suite** once npm is functional — unchanged blocker.
2. **CANARY mode** — designed in [`LIVE_VALIDATION_AND_CANARY.md`](LIVE_VALIDATION_AND_CANARY.md) (new in this pass, full Phase 7/8 checklist and rollback triggers), not built. The one concrete pending change it names: `upload_youtube.py` needs a `CANARY_MODE` flag forcing `privacyStatus=unlisted` — small, isolated, intentionally deferred to when canary work actually begins.
3. **YouTube OAuth rotation** — unchanged blocker.
4. **`upload_youtube.py` idempotency integration** — the reconciliation logic itself is now fully built and tested (`youtube/v2/idempotency.py`, this pass); what remains is wiring `should_attempt_upload()`/`begin_upload_attempt()`/`complete_upload_attempt()` around the actual `upload_youtube.py` call, deliberately left for the same PR that does the CANARY integration (item 2) since they touch the same file.
5. **Data backfill script** (optional) — unchanged, still optional.
6. **ChannelRegistry consolidation** (new, from [`ARCHITECTURE_REVIEW.md`](ARCHITECTURE_REVIEW.md) finding #2 / [`OBSERVABILITY_PERFORMANCE_SECURITY_REVIEW.md`](OBSERVABILITY_PERFORMANCE_SECURITY_REVIEW.md)'s five-year review) — not a Stage A blocker, but the highest-value maintainability follow-up for whenever a 4th channel is actually being considered.

## Sign-off gate
Unchanged: Stage A should not begin until items 1-3 above are complete, in addition to the full guardrail/test checklist.
