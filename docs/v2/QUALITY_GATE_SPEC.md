# Quality Gate Spec

The last stop before a video reaches `upload_status="approved"`. A video does not upload automatically unless it passes every enabled check — implemented in `youtube/v2/quality_gate.py`, fully testable since it's a deterministic rules engine over the outputs of the Evidence Engine, Scene Planner, and Visual Engine.

## Checks (each independently configurable on/off, with a pass/fail/warn severity)

| Check | Source | Severity if failed |
|---|---|---|
| Topic passed scoring | `topics.passes_threshold()` | reject |
| Evidence sufficient | `EvidenceBrief.validation_status == "passed"` | reject |
| No unsupported claims | `evidence.scan_for_overclaims()` empty | reject (or force human review if `ALLOW_OVERCLAIM_REVIEW`) |
| Visual-semantic relevance threshold met | mean `SceneRecord.semantic_relevance_score` ≥ threshold | reject |
| Visual-novelty threshold met | mean `SceneRecord.novelty_score` ≥ threshold | warn (human review) |
| Duplicate threshold not exceeded | `visual.check_for_duplicate()` across all scene assets | reject if any exact duplicate; warn if near-duplicate count > threshold |
| Minimum meaningful scene changes met | `len(scenes) >= CHANNEL_MIN_SCENES[channel]` | reject |
| Captions readable / don't obscure key content | structural check (caption zone vs. scene's key-content zone, from `SceneRecord.visual_subject` metadata) | warn |
| Audio present and intelligible | `AudioResult` file exists and duration > 0 | reject |
| Duration valid | within the channel's configured target range | warn |
| No blank/corrupted clips | each `SceneRecord.source_asset_ids` resolves to a real, non-zero-byte file | reject |
| No accidental static video | at least one scene pair with meaningfully different perceptual hashes (direct fix for the audit's zero-view static-video finding) | reject |
| No forced affiliate mismatch | if `cta_type == "affiliate"`, affiliate keywords must substring-match the topic (confirmed working logic in `generate_script.py`, re-checked here) | reject |
| Channel identity match | `format_id` and `media_type` choices are in that channel's allowed set ([CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)) | reject |
| Output file valid | file exists, playable duration matches expected | reject |
| Upload metadata valid | title/description/tags within YouTube's length limits | reject |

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

A `reject`-severity failure always sets `passed=False`. A `warn`-severity failure sets `requires_human_review=True` but does not block the video from entering `pending_review` — it blocks *automatic* upload, not generation.

## Human approval workflow (rollout-phase, `HUMAN_APPROVAL_REQUIRED` flag)

Every video that reaches `upload_status="pending_review"` (whether from a warn or simply because the flag forces review on everything during Stage A) surfaces, in the dashboard's Human Approval section ([DASHBOARD_SPEC.md](DASHBOARD_SPEC.md)):
- Preview (rendered video or, if `generate_video.py` step hasn't run yet in DRY_RUN, the scene-by-scene storyboard)
- Full scene plan
- Full script
- Evidence summary (central question, core claim, calculation checks with computed vs. claimed values)
- All Quality Gate scores, pass/fail/warn per check
- Rejection reasons in plain language
- Approve / Revise / Reject control, writing back to `VideoRecord.upload_status`

**Designed to be reduced later without deletion**: `HUMAN_APPROVAL_REQUIRED=false` simply means the gate's `passed=True` result alone is sufficient for `upload_status="approved"` — the review UI and data model stay identical, only the auto-advance behavior changes. No component needs to be removed to reduce review friction later, only a flag flipped once Stage B/C promotion criteria are met ([V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md#cadence-rollout)).
