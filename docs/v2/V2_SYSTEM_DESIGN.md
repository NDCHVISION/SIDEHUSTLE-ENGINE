# V2 System Design

Covers the Topic & Format Engine, Script/Narration + provider adapter, cadence rollout, and reliability — the parts of the pipeline that sit between "channel strategy" and "evidence/scene/visual" in [EXECUTIVE_ARCHITECTURE.md](EXECUTIVE_ARCHITECTURE.md)'s diagram.

## Topic & Format Engine

Replaces `pipeline.py`'s `_select_topic()` (bare `random.choice()` across three tiers, confirmed no dedup anywhere, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)) with scored, cooled-down candidates.

### Scoring dimensions (per candidate topic)
Channel fit, specificity, curiosity, educational value, evidence availability, demonstrability, visual potential, novelty, saturation risk, monetization fit, historical performance, recent-topic similarity, audience relevance. Each dimension scores 0-10; a configurable weighted sum per channel (weights live in [CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)-adjacent config, not hardcoded) produces a final score. Candidates below a configurable threshold (`TOPIC_MIN_SCORE`, default 6.0) are rejected before evidence-gathering even starts — this is deliberately upstream of the more expensive Evidence Engine step.

### Cooldowns (real, implemented — see `youtube/v2/topics.py`)
Exact topics, topic clusters, hooks, opening-frame concepts, visual archetypes, affiliate offers, and repeated franchises all get cooldown windows, queried against `StorageAdapter.get_recent_topics()`/`get_recent_hooks()` ([DATA_MODEL.md](DATA_MODEL.md)). **A successful topic is never permanently banned** — cooldown expires, and reuse is allowed once evidence/object/comparison/angle is materially different (checked via the topic_cluster granularity: same cluster within the cooldown window requires a similarity check against the specific past topic_id, not just the cluster).

This directly targets the confirmed "$50k hotel room" (9× reuse) and "AI tax prep" (4-5× reuse) findings — those topics aren't banned in V2, they're rate-limited.

### Hook generation and scoring
At least 5 hook candidates generated per selected topic+evidence (never a random pick from a static file — direct replacement for `pipeline.py:259`'s `random.choice(hooks)`). Each candidate scored for specificity, curiosity, credibility, clarity, fit with the first visual, fit with the actual proof, lack of cliché, lack of unsupported exaggeration. Generation itself requires an LLM call (OpenAI, already funded) — the *scoring* can run heuristically (regex/keyword checks for vague language, presence of a specific number, length) as a cheap pre-filter before an optional LLM-based final rank, keeping cost down per [COST_MODEL.md](COST_MODEL.md).

## Script & Narration

### Structure (configurable duration, not fixed to 45s)
```
0.0–1.0s    Immediate visual premise
1.0–4.0s    Specific hook / tension
4.0–20.0s   Proof, calculation, comparison, or demonstration
20.0–35.0s  Explanation and implication
final 3-5s  Conclusion + CTA
```
Target duration ranges are configurable per video (20-30s / 30-40s / 40-55s), selected by the Evidence Engine based on how much proof the idea actually needs — not forced to a fixed length the way `SYSTEM_PROMPT_SHORT` in `generate_script.py` currently hardcodes "45 seconds total."

### CTA system
`subscribe | tool | affiliate | none`. Affiliate CTA requires: direct relevance to the specific video's proof, an active affiliate relationship, honest benefit, natural placement, no unsupported claims, no damage to educational integrity. **During rollout, `monetization_mode` defaults to `growth_priority`** — most videos favor audience growth over affiliate promotion, reversing the current system's ~48% Finance-video affiliate-mention rate ([docs/audits/YOUTUBE_PERFORMANCE_AUDIT.md](../audits/YOUTUBE_PERFORMANCE_AUDIT.md)) as a deliberate rollout-phase choice, not a permanent ban on affiliate content.

### Provider adapter
```python
class ScriptProvider(Protocol):
    def generate_script(self, prompt: ScriptPrompt) -> ScriptResult: ...

class VoiceProvider(Protocol):
    def synthesize(self, script: str, voice_config: VoiceConfig) -> AudioResult: ...
```
Concrete providers already funded and confirmed live ([CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §1): `OpenAIScriptProvider` (GPT-4o), `ElevenLabsVoiceProvider` with `GTTSVoiceProvider` fallback (both already exist in `generate_voice.py` — V2 wraps rather than replaces). Every call logs: provider, model, prompt version, temperature, retry count, generation cost, generation latency — attached to the `VideoRecord`. Anthropic is defined as a second `ScriptProvider` implementation for future use (the dead `ANTHROPIC_API_KEY` secret already exists) but is **not** the default — OpenAI remains default since it's the proven, currently-working path.

## Cadence rollout

Per the mission's non-negotiable guardrails: **cadence is not increased automatically.** Full detail lives in [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md); summary:

**Stage A** — 1 video/channel/day, human review required (`HUMAN_APPROVAL_REQUIRED=true`), confirms analytics/quality-gate/storage/dashboard truth are all working correctly against real production data.

**Stage B** — Luxury stays at 1/day as a *control* (guardrail #12 — never used as an experiment subject just because it's convenient). Finance and Tech each test one improved format per day, compared against the historical baseline already captured in [docs/audits/youtube_video_dataset.csv](../audits/youtube_video_dataset.csv).

**Stage C** — 2/day only for a channel meeting *all* promotion criteria: no critical pipeline failures for 14 days, analytics completeness above 95%, zero quality-gate bypasses, ≥10 accepted uploads in the tested format, median viewed-vs-swiped improvement, median retention improvement, subscriber conversion not worsening, duplicate rate below threshold, cost-per-accepted-video within budget ([COST_MODEL.md](COST_MODEL.md)).

When 2/day is active for a channel: separate uploads by a configurable interval, avoid competing topic clusters same-day, use distinct formats, prevent near-duplicate openings (via the Visual Engine's opening-frame similarity check), and never publish a second video merely to hit quota — if nothing clears the Quality Gate, the day publishes once, not twice.

## Reliability patterns

Per guardrail requiring configurable/logged/testable/reversible behavior, and per Phase 12's explicit asks:
- **Retries**: bounded exponential backoff on all external API calls (OpenAI, ElevenLabs, Pexels, Pixabay, YouTube), max 3 attempts, matching the existing pattern already in `generate_script.py` (`MAX_RETRIES = 3`) — extended to the other providers that currently have none.
- **Idempotent upload**: before uploading, check `VideoRecord.youtube_video_id` — if already set, skip (direct fix for the theoretical double-upload risk if a workflow retries after a partial failure).
- **Timeouts**: every provider call already has an explicit `REQUEST_TIMEOUT` in the current codebase (confirmed: `ab_test.py`, `fetch_footage.py`, `generate_ai_footage.py`, `research.py`) — preserved, not weakened.
- **Circuit breaker**: if a provider fails 3 consecutive times within a run, skip it for the remainder of that run's scene plan (fall through to the next media-mixer choice) rather than retrying it per-scene.
- **Dead-letter queue**: a video that fails the Quality Gate or a pipeline step writes a `VideoRecord` with `upload_status="rejected"` or the appropriate failure state, persisted (not discarded) — visible in the dashboard's Content Queue section ([DASHBOARD_SPEC.md](DASHBOARD_SPEC.md)) instead of vanishing into an ephemeral GitHub Actions log.
- **Artifact retention**: `DRY_RUN` mode's generated artifacts (script, scene plan, preview) persist for human review; `_cleanup_temp()`'s existing pattern (delete only on confirmed success) is preserved and extended to also clean up on confirmed *rejection* — only genuinely orphaned mid-failure temp files should accumulate, and those get a scheduled cleanup step (new) rather than none (current state, confirmed in [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) as a gap).
- **Provider fallback discipline**: if a fallback would produce unacceptably low quality (e.g. all footage sources exhausted, script generation failed entirely), **hold the upload instead of publishing degraded content** — this is a deliberate reversal of the current silent-degradation posture.
