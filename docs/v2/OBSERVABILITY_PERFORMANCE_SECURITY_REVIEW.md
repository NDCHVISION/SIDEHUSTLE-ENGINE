# Observability, Performance, Security & Five-Year Review

Phases 9-12 of the hardening pass, combined since each is a review producing recommendations rather than large new subsystems (per instruction: "only optimize where measurable benefit exists," "strengthen anything that threatens long-term maintainability" — not "rebuild proactively").

## Phase 9 — Observability

### What every pipeline stage now exposes (confirmed by re-reading, not assumed)
| Stage | Success/failure | Latency | Cost | Provider | Fallback reason | Quality scores | Data completeness |
|---|---|---|---|---|---|---|---|
| Script generation | ✅ `GenerationLog.succeeded` | ✅ `latency_seconds` | ✅ `cost_usd` | ✅ `provider`/`model` | n/a (no fallback path in `OpenAIScriptProvider`) | — | — |
| Voice synthesis | ✅ `AudioResult.log.succeeded` | ✅ | ✅ | ✅ `provider_used` (this pass's original build already fixed the silent-fallback gap) | ✅ `provider_used` distinguishes elevenlabs/gtts | — | — |
| Topic scoring | — (deterministic, no failure mode) | — | n/a (free) | n/a | — | ✅ `score_candidate()` | — |
| Evidence validation | ✅ `EvidenceBrief.validation_status` | — | n/a (free) | n/a | — | ✅ `validation_notes` | — |
| Visual/scene planning | — (deterministic) | — | n/a (free tier) or `cost_usd` if `V2_AI_FOOTAGE` | ✅ `media_type` | ✅ `select_media_type()`'s fallthrough is traceable via which `media_type` was ultimately chosen | ✅ `semantic_relevance_score`/`novelty_score` | — |
| Quality Gate | ✅ `QualityGateResult.passed` per-check | — | n/a | n/a | — | ✅ every `CheckResult` | — |
| Upload (designed, not yet wired) | ✅ `UploadIntent.status` | — (not captured yet) | n/a | n/a | n/a | n/a | — |
| Analytics capture | ✅ `PerformanceSnapshot.status`/per-metric `DataState` | — | n/a | ✅ `source` field | n/a | — | **gap, see below** |

### Real gap found: data completeness is not yet a first-class metric
[DASHBOARD_SPEC.md](DASHBOARD_SPEC.md)'s "Analytics Completeness" section describes computing "% of published videos with a snapshot at each capture horizon" but no code in `youtube/v2/` currently computes this — it's specified, not built. **Recommended follow-up** (small, isolated, not built in this pass since it depends on real capture-horizon data that doesn't exist until videos are actually live): a `compute_analytics_completeness(storage, channel, horizon) -> float` function in `youtube/v2/experiments.py` or a new `youtube/v2/observability.py`, querying `get_performance_history()` per video and checking whether a snapshot exists near each expected horizon.

### Real gap found: upload latency isn't captured anywhere
Once `upload_youtube.py` integration happens (Phase 8 canary work), the actual upload call's latency should get the same `GenerationLog`-style treatment the script/voice providers already have. Noted as a natural extension of the existing pattern, not a new pattern to invent.

## Phase 10 — Performance

Reviewed per docs/v2/ARCHITECTURE_REVIEW.md findings #4 and #6 (already identified, not re-discovered here):
- **Unindexed perceptual-hash duplicate checks** (`visual.py`'s `check_for_duplicate()`, O(n) per check) — fine at current scale (dry-run validated at single-digit assets), a real concern once a channel has thousands of assets. **No code change in this pass** — the fix (an LSH/approximate-nearest-neighbor index) is a new subsystem, not a tweak, and should be sized against real asset volume once V2 is live, not built against a guess.
- **Unbounded/unpaginated storage queries** (`get_performance_history()`, `find_assets_by_channel()`, etc.) — same reasoning: real, documented, deliberately not fixed speculatively.
- **`LocalFileStorageAdapter` re-reads the entire NDJSON file per call** — acceptable since this backend is explicitly test/dry-run-only (never production, confirmed by `get_storage_adapter()`'s `STORAGE_BACKEND` default of `redis`); no action needed.
- **No caching layer anywhere** — not needed yet; nothing in the current call patterns (one video generated at a time, low daily volume) exhibits repeated-read pressure that caching would meaningfully help. Revisit if/when cadence reaches Stage C (2x/day) and dashboard read volume grows with it.

**Nothing in this pass changes runtime performance-critical code** — every finding above is a documented, sized, deliberately-deferred recommendation, consistent with "only optimize where measurable benefit exists."

## Phase 11 — Security

- **Credential management**: [SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md) (original build) already covers OAuth rotation; unchanged by this pass. No new secrets were introduced by any hardening-pass code (`schema.py`, `experiments.py`, `quality_gate.py`, `idempotency.py` are all pure logic/storage, no new provider credentials).
- **Asset licensing**: this pass's Phase 2 added `license_status`/`commercial_rights`/`verification_timestamp` to `AssetRecord`, defaulting conservatively to `"unknown"`/`False` — the system now has somewhere to *record* licensing status, though nothing yet automatically verifies it (Pexels/Pixabay's own terms are the actual license; a future improvement could snapshot the provider's stated license text into `provider_metadata` at fetch time — not built here, flagged as a natural Phase 6-adjacent follow-up).
- **Least privilege**: the Upstash Redis token used by `RedisStorageAdapter` is the same token the Vercel dashboard already uses (confirmed, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)) — it has full read/write access to the whole Redis instance, not scoped to the `v2:*` key namespace this pass introduces. Upstash doesn't support key-prefix-scoped tokens on the free/current tier as far as this review could determine without live account access; **flagged as a real but currently unactionable gap**, not silently ignored.
- **Idempotency keys are not secrets** — `compute_idempotency_key()` uses SHA-256 of channel+video_id+content, deterministic and non-sensitive; no risk in it being observable in logs/dashboard.
- **No new upload permission surface** — `youtube/v2/idempotency.py` never calls the YouTube API itself; it only manages local/Redis state around where a future integration would call it.

## Phase 12 — Five-Year Maintainability

| Question | Answer, grounded in what actually exists |
|---|---|
| Will future engineers understand this? | Every module has a docstring explaining *why*, not just *what*, and cites the specific audit/architecture-review finding that motivated it — a future engineer can trace any design decision back to its evidence. |
| Can new channels be added easily? | **No — this is the one finding this pass did NOT fix** (ARCHITECTURE_REVIEW.md finding #2: channel config scattered across `schema.py`, `topics.py`, `visual.py`, `quality_gate.py`). Still the single highest-value follow-up, deliberately not built now to avoid touching every existing module's channel-lookup call sites in one already-large pass. |
| Can providers be swapped? | Yes — `ScriptProvider`/`VoiceProvider` Protocols (`providers.py`) and `StorageAdapter` Protocol (`storage.py`) are the two swap points, both already proven (Local vs. Redis storage; OpenAI wrapper vs. the Protocol interface). |
| Can models evolve? | Yes — `model_provider`/`model_name`/`prompt_version` are tracked per-video (`VideoRecord`), so a model change is visible in the data, not just in code. |
| Can schemas evolve? | Yes, now — this pass's biggest structural contribution. Per-type `schema_version` + `migrate_record()` with real, tested migrations. |
| Can dashboards evolve? | Yes — `web/lib/pipeline/v2/schema.ts` mirrors the Python truth model with a parity test; new dashboard sections are additive components following the existing `ChannelCard` pattern. |
| Can experiments evolve? | Yes — `decide_experiment_outcome()`'s effect-size threshold, alpha, and bootstrap resample count are all parameters, not constants baked into the function body. |
| Can scaling occur without major rewrites? | Mostly — the two identified scaling gaps (unindexed dup-check, unpaginated queries) are real but *isolated*: fixing either means changing `visual.py`'s duplicate-check internals or `storage.py`'s query methods, not the schema, not the callers, not the Quality Gate. That's the actual test of "no major rewrite required," and it passes. |

### The one thing this review recommends but does not build
A `ChannelRegistry` consolidating the four scattered channel-config dicts (`schema.py`'s `Literal` type, `topics.py`'s `DEFAULT_WEIGHTS`, `visual.py`'s `CHANNEL_ALLOWED_MEDIA`, `quality_gate.py`'s `CHANNEL_MIN_SCENES`) into one source of truth. Sized at roughly one new module + touching 4 existing files' channel-lookup call sites (not their logic) — a real, bounded, well-understood piece of work, intentionally left for its own dedicated PR rather than folded into an already-large hardening pass, per "do not rewrite working systems" and "do not over-engineer."
