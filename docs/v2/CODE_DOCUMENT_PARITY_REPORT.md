# Code / Documentation Parity Report

Direct verification, not assumption — every "0 mentions" figure below was produced by `grep -c` against the actual doc files before this report was written. Confirms the user's premise: the hardening-pass code is real and tested, but three spec docs written during the *original* build were never updated to describe it, and `dry_run_results.json` predates the hardening pass entirely (it still shows the exact truncated-title/unrejected-hook-score symptoms the hardening pass's own Quality Gate checks should have caught, because — as this audit found — they were never wired into `dry_run.py`'s inputs).

## Summary table

| Feature | Status | Code path | Test path | Doc section | Agree? | Correction |
|---|---|---|---|---|---|---|
| `MetricValue` wrapper | ✅ Implemented | `youtube/v2/schema.py:79` | `tests/v2/test_schema_hardening.py::TestMetricValue` (8 tests) | `DATA_MODEL.md` (pre-hardening version) | ❌ **0 mentions** — doc still describes the old ad-hoc `field`+`field_state` pairing as if it were the only pattern | Rewrite `DATA_MODEL.md`'s PERFORMANCE_SNAPSHOT section |
| Per-type `schema_version` | ✅ Implemented | `youtube/v2/schema.py:29` (`VIDEO_RECORD_SCHEMA_VERSION` etc., one const per record type) | `tests/v2/test_schema_hardening.py::TestSchemaMigration` | `DATA_MODEL.md` | ❌ doc describes a single shared `SCHEMA_VERSION` constant (accurate for the *original* build, wrong now) | Update to describe per-type versions |
| Migration functions (`migrate_record`) | ✅ Implemented, wired into storage | `youtube/v2/schema.py:454`; called from `youtube/v2/storage.py`'s `_dict_to_video`/`_dict_to_asset`/`_dict_to_snapshot` | `test_schema_hardening.py::TestSchemaMigration` (7 tests) + `test_storage.py::test_old_v1_snapshot_dict_deserializes_via_migration` (integration, real storage round-trip) | `DATA_MODEL.md` | ❌ **not mentioned at all** | Add a "Schema evolution" section |
| Pipeline lineage (`pipeline_run_id`, `experiment_id`, `revision_id`, `parent_video_id`, `generation_id`, `upload_attempt_id`, `content_fingerprint`, `idempotency_key`) | ✅ Implemented | `youtube/v2/schema.py` `VideoRecord`, lines ~169-176 | `test_schema_hardening.py::TestVideoRecordLineage` | `DATA_MODEL.md` | ❌ **not mentioned** — `DATA_MODEL.md`'s `VideoRecord` field list predates all 8 fields | Add lineage fields to the `VideoRecord` listing |
| Asset lineage (`license_status`, `commercial_rights`, `verification_timestamp`, `provider_metadata`, `videos_used_in`, `cooldown_history`) | ✅ Implemented | `youtube/v2/schema.py` `AssetRecord`, `record_reuse()` method | `test_schema_hardening.py::TestAssetRecordLineage` | `DATA_MODEL.md` | ❌ **not mentioned** | Add to `AssetRecord` listing |
| `UploadIntent` / idempotency | ✅ Implemented, NOT yet wired into live upload | `youtube/v2/schema.py:359`, `youtube/v2/idempotency.py` (full module) | `test_idempotency.py` (13 tests, real lifecycle including crash recovery) | `DATA_MODEL.md` | ❌ **entire record type absent from the doc** | Add a new `UPLOAD_INTENT` section |
| Practical effect-size threshold | ✅ Implemented, gates promotion | `youtube/v2/experiments.py:157` (`compute_effect_size`), used in `decide_experiment_outcome()` | `test_experiments_hardening.py::TestDualCriteriaPromotion` (6 tests) | `ANALYTICS_AND_EXPERIMENTATION.md` | ❌ **0 mentions** — doc describes promotion as significance-only (accurate pre-hardening, false now) | Rewrite the promotion-logic section |
| Bootstrap confidence interval | ✅ Implemented, attached to every decision (non-blocking, transparency) | `youtube/v2/experiments.py:210` | `test_experiments_hardening.py::TestBootstrapConfidenceInterval` (5 tests) | `ANALYTICS_AND_EXPERIMENTATION.md` | ❌ **0 mentions** | Add a "Bootstrap CI" section |
| Title-integrity validation | ✅ Implemented | `youtube/v2/quality_gate.py:247` (`_check_title_quality`) | `test_quality_gate_hardening.py::TestTitleQuality` (5 tests) | `QUALITY_GATE_SPEC.md` | ❌ **0 mentions**; **also confirmed NOT actually exercised by `dry_run.py`** (see Critical Finding below) | Add to spec's check table; fix `dry_run.py` |
| Caption validation | ✅ Implemented | `youtube/v2/quality_gate.py:297` (`_check_captions_non_empty`) | `test_quality_gate_hardening.py::TestCaptionsNonEmpty` (4 tests) | `QUALITY_GATE_SPEC.md` | ❌ **0 mentions**; also not exercised by `dry_run.py` (no `captions_text` ever passed) | Add to spec; fix `dry_run.py` |
| Duplicate-opening validation | ✅ Implemented | `youtube/v2/quality_gate.py:277` (`_check_no_duplicate_opening_in_catalog`) | `test_quality_gate_hardening.py::TestDuplicateOpeningAcrossCatalog` (2 tests) | `QUALITY_GATE_SPEC.md` | ❌ **0 mentions**; also not exercised by `dry_run.py` (defaults `False`, no real check wired in stub mode) | Add to spec; document as a live-mode-only check in stub runs (see Phase 3 fix) |
| Hook-score handling | ❌ **NOT implemented** | `youtube/v2/topics.py`'s `score_hook()`/`rank_hooks()` compute a score; **no threshold check exists anywhere in `quality_gate.py`** | none (nothing to test) | `QUALITY_GATE_SPEC.md` | ❌ Not claimed as done anywhere, but this is the exact defect the mission's Phase 3 flags — a computed score with zero gating | **New code required** — added in this pass, see below |
| Affiliate controls | ❌ **NOT implemented** | none | none | none | n/a — genuinely new scope, not a doc-drift issue | Built in Phase 4 of this pass |

## Critical finding: the hardening-pass Quality Gate checks were built correctly but never wired into `dry_run.py`

This is the direct explanation for what the mission's Phase 3 observed in the existing `dry_run_results.json`: titles truncated mid-word, and a hook score of 4.0 with no rejection or review flag.

Confirmed by direct read of `youtube/v2/dry_run.py`'s `QualityGateInputs(...)` construction (pre-fix, this session):
```python
gate_inputs = QualityGateInputs(
    video_id=video.video_id, channel=channel, topic_score=topic_score,
    evidence_brief=brief, scenes=scenes, format_id=topic["format_id"],
    media_types_used=list({s.media_type for s in scenes}),
    exact_duplicate_found=False, near_duplicate_count=0,
    cta_type="subscribe", affiliate_keyword_matched=None,
    audio_file_exists=True, audio_duration_seconds=32.0,
    duration_seconds=32.0, target_duration_range=(20.0, 40.0),
    output_file_valid=True, title_length=len(video.title),
    description_length=200, tag_count=6, scene_asset_files_valid=True,
)
```
`title=` is never passed (only `title_length`), so `_check_title_quality` always short-circuited to "title text not supplied — n/a" and never actually inspected the real title string. `captions_text=` is never passed, same n/a short-circuit for `_check_captions_non_empty`. Neither `opening_frame_near_duplicate` nor a hook-score field existed as inputs at all. **The checks work — proven by 11 passing unit tests against them directly — but the pipeline that produces `dry_run_results.json` never exercised them.** This is precisely a code/documentation/*integration* parity gap: the Quality Gate spec and its own unit tests describe and prove correct behavior in isolation, while the actual artifact the mission is judging (`dry_run_results.json`) was generated by code that doesn't call that behavior.

Root cause: `youtube/v2/dry_run.py`'s title construction (`title=topic["hook"][:80]`, a naive character slice) is *itself* the exact truncation-bug pattern `_check_title_quality` exists to catch — and because the check wasn't wired in, the bug in the stub content generator went uncaught by its own designed safeguard.

**Fixed in this pass** — see [`PRODUCTION_READINESS_CHECKLIST.md`](PRODUCTION_READINESS_CHECKLIST.md) and the regenerated [`dry_run_results.json`](dry_run_results.json).

## Doc corrections made in this pass
- `DATA_MODEL.md` — rewritten to describe `MetricValue`, per-type `schema_version`, all lineage fields, and `UploadIntent`.
- `ANALYTICS_AND_EXPERIMENTATION.md` — rewritten to describe the dual-criteria (significance + effect size) promotion gate and the bootstrap CI.
- `QUALITY_GATE_SPEC.md` — rewritten to list all 18 checks including the 3 hardening-pass additions and the new hook-score check, and to document which checks are stub-mode-limited vs. live-mode-only.
