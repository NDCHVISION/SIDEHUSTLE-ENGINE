# Quality Gate Spec

The last stop before a video reaches `upload_status="approved"`. A video does not upload automatically unless every reject-severity check passes — implemented in `youtube/v2/quality_gate.py`, a deterministic rules engine over the outputs of the Topic, Evidence, Scene, and Visual engines. `ALL_CHECKS` currently runs **21 checks** (confirmed by direct read, kept in sync with this table — see [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md) for why this doc previously drifted from the code by 4 checks; check #20 was added in the live-generation pass, see [`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md); check #21 was added after the first real live batch exposed that checks #4/#5/#8/#14 all validate the PLANNED scene metadata, not the rendered output — see [`LIVE_GENERATION.md`](LIVE_GENERATION.md)'s "Known limitation, found and fixed" note).

## Checks (each independently severity-tagged: reject or warn)

| # | Check name (`CheckResult.name`) | What it verifies | Severity | Stub-mode (`dry_run.py`) status |
|---|---|---|---|---|
| 1 | `topic_passed_scoring` | `topic_score >= DEFAULT_TOPIC_SCORE_THRESHOLD` (6.0) | reject | fully exercised |
| 2 | `evidence_sufficient` | `EvidenceBrief.validation_status == "passed"` | reject | fully exercised |
| 3 | `no_unsupported_claims` | `evidence.scan_for_overclaims()` returns no flags | reject | fully exercised |
| 4 | `visual_semantic_relevance` | mean `SceneRecord.semantic_relevance_score` ≥ 6.0 | reject | fully exercised |
| 5 | `visual_novelty` | mean `SceneRecord.novelty_score` ≥ 5.0 | warn | fully exercised |
| 6 | `duplicate_threshold` | `exact_duplicate_found` / `near_duplicate_count` inputs | reject if exact; warn if near-dup count exceeds threshold | inputs default to no-duplicate — real duplicate detection needs real assets, exercised in `--live` mode only |
| 7 | `minimum_scene_changes` | `len(scenes) >= CHANNEL_MIN_SCENES[channel]` (3 for all three channels) | reject | fully exercised |
| 8 | `no_accidental_static_video` | at least one meaningful `novelty_score` spread across scenes (>0.5) — direct fix for the audit's confirmed zero-view static-video finding | reject | fully exercised |
| 9 | `no_duplicate_opening_in_catalog` | `opening_frame_near_duplicate` input, computed upstream by the Visual Engine comparing the opening scene's perceptual hash against the channel's recent catalog | reject | **stub-mode limited**: defaults `False` (no real image exists in stub mode to hash-compare); real check only fires in `--live` mode |
| 10 | `no_forced_affiliate_mismatch` | if `cta_type == "affiliate"`, `affiliate_keyword_matched` must be true | reject | n/a in Stage A/B — `cta_type` defaults to `"subscribe"` under growth-priority monetization, see [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md) |
| 11 | `channel_identity_match` | `format_id`/`media_type` choices are in the channel's allowed set ([`CHANNEL_STRATEGIES.md`](CHANNEL_STRATEGIES.md), `visual.CHANNEL_ALLOWED_MEDIA`) | reject | fully exercised |
| 12 | `audio_present_and_intelligible` | audio file exists, duration > 0 | reject | stub audio duration always set — real intelligibility needs `--live` mode |
| 13 | `duration_valid` | within the channel's configured target range | warn | fully exercised |
| 14 | `no_blank_or_corrupted_clips` | every scene's assets resolve to a real, valid file | reject | stub always valid — real check needs `--live` mode |
| 15 | `output_file_valid` | rendered output file exists, playable duration matches | reject | stub always valid — real check needs `--live` mode |
| 16 | `upload_metadata_valid` | title ≤100 chars, description ≤5000 chars, tags ≤30 | reject | fully exercised |
| 17 | `title_quality` | no banned clickbait patterns; not truncated mid-word at the 100-char YouTube limit (`youtube/ab_test.py:85`'s confirmed real bug shape) | reject | **fixed in this pass** — previously never received real title text (see [`CODE_DOCUMENT_PARITY_REPORT.md`](CODE_DOCUMENT_PARITY_REPORT.md)); now fully exercised |
| 18 | `captions_non_empty` | captions text supplied and non-blank | reject | **fixed in this pass** — previously never received real caption text; now exercised with a stub-mode caption derived from the hook text (a real pipeline would generate this from actual rendered narration timing) |
| 19 | `hook_score_threshold` | `topics.score_hook()`'s 0-10 score vs. `CHANNEL_MIN_HOOK_SCORE` (6.0) / `HOOK_SCORE_REJECT_BELOW` (3.0) | reject below 3.0; warn between 3.0-6.0 | previously did not exist at all; `topics.rank_hooks()` computed a score that was reported but never gated on, confirmed root cause of a hook scoring 4.0 reaching `dry_run_results.json` with `upload_status=approved` and zero review signal |
| 20 | `tech_demonstration_has_screen_recording` | For `channel=="tech"` videos whose evidence brief carries a demonstration claim (`demonstration_requirements` non-empty), at least one scene must have `media_type=="screen_recording"` | reject | **new in this pass** (Phase 10, [`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md)) — n/a for non-tech channels and non-demonstration Tech videos; in stub-mode `dry_run.py`, `select_media_type("tech", ...)` already resolves to `screen_recording` first in the channel's allowed-media priority order, so this passes trivially in stub mode — it becomes a real, meaningful gate only in `--live` mode, where a genuine screen-recording asset must actually exist |
| 21 | `live_render_has_real_visual_variance` | `measured_visual_variance` (a real post-render ffmpeg scene-change-score measurement, `youtube/v2/live_generation.py`'s `measure_visual_variance()`) must be ≥ `VISUAL_VARIANCE_REJECT_BELOW` (**0.01**, recalibrated — see below) | reject | **new in this pass** — direct fix for the confirmed defect that the first live Finance batch's Quality Gate reported checks #4/#5/#8/#14 (semantic relevance, novelty, no-static-video, no-blank-clips) as all passing for a video that actually rendered as a solid black frame, because those checks all validate the PLANNED scene metadata (hardcoded novelty/relevance scores in `_SCENE_BEATS`), never the rendered output itself. n/a in stub mode (no rendered file exists to measure); only meaningful in `--live` mode, where it looks at the real file. **Recalibrated after the first graphics-only validation run**: initially set to 0.10 based on a hard-cut-footage calibration test; a real single-video run then measured legitimate counter-graphic content at 0.042-0.052, indistinguishable from the confirmed-bad video's own 0.044 once captions are involved (captions dominate the measured signal in both cases). Lowered to 0.01 — now a weak secondary sanity floor (catches literally zero visual change anywhere, captions included), not the primary defense. `scene_asset_files_valid` (check #14 in this table, hardened this same pass) is the real, ground-truth fix for the original bug — it checks whether real asset files actually exist, not pixel statistics. See [`LIVE_GENERATION.md`](LIVE_GENERATION.md)'s recalibration note for the full empirical data. |

**Correction to the original spec draft**: an earlier version of this document described caption validation as "structural (caption zone vs. scene's key-content zone)" — that richer spatial check was never built. What exists (`captions_non_empty`) is simpler: presence/non-emptiness only. The spatial-placement check remains a real, undone idea, not a mislabeled implementation — flagged here rather than left as an implied-but-false claim.

## Result

```python
@dataclass
class QualityGateResult:
    video_id: str
    passed: bool
    requires_human_review: bool
    failed_checks: list[CheckResult]
    warned_checks: list[CheckResult]
    passed_checks: list[CheckResult]
```

A `reject`-severity failure always sets `passed=False`. A `warn`-severity failure sets `requires_human_review=True` but does not block the video from entering `pending_review` — it blocks *automatic* upload, not generation. Confirmed live via the regenerated [`dry_run_results.json`](dry_run_results.json): a Tech video with `hook_score=4.0` shows `quality_gate_passed=true, requires_human_review=true, upload_status="pending_review"` — the warn path working exactly as specified.

## Human approval workflow (rollout-phase, `HUMAN_APPROVAL_REQUIRED` flag)

Every video that reaches `upload_status="pending_review"` (whether from a warn or simply because the flag forces review on everything during Stage A) surfaces, in the dashboard's Human Approval section ([`DASHBOARD_SPEC.md`](DASHBOARD_SPEC.md)):
- Preview (rendered video, or the scene-by-scene storyboard in stub/`dry_run.py` mode)
- Full scene plan
- Full script
- Evidence summary (central question, core claim, calculation checks with computed vs. claimed values)
- All Quality Gate scores, pass/fail/warn per check — now 19, not 15
- Rejection reasons in plain language (`CheckResult.message`, confirmed human-readable in the regenerated dry-run output, e.g. `"hook_score=4.0 is below channel='tech''s minimum (6.0)..."`)
- Approve / Revise / Reject control, writing back to `VideoRecord.upload_status`
- Affiliate/referral status (`monetization_mode`, `affiliate_status`, `referral_link_status` — added this pass, see [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md))

**Designed to be reduced later without deletion**: `HUMAN_APPROVAL_REQUIRED=false` simply means the gate's `passed=True` result alone is sufficient for `upload_status="approved"` — the review UI and data model stay identical, only the auto-advance behavior changes.
