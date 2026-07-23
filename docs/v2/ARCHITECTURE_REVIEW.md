# Final Architecture Review

Critical re-read of the entire `youtube/v2/` + `web/lib/pipeline/v2/` implementation (2,624 lines of Python across 10 modules, 189 passing tests) before any further changes. Per instruction: things that are already good are left alone — this document exists to name what genuinely needs hardening, not to justify rewriting what works.

## What's already correct — explicitly not touched in this pass

- The `DataState` enum and its enforcement in `PerformanceSnapshot.__post_init__` (`_require_state_pair`) — the core truth-telling mechanism is sound.
- `StorageAdapter` protocol + dual Local/Redis implementation — the right abstraction boundary, correctly swappable.
- The free-tier-first media mixer priority logic in `visual.py` — correct after the bug fixes made during the original build; no further change needed.
- The Quality Gate's check/severity/aggregate structure — sound design, extended (not replaced) below.
- `flags.py` — the flag matrix and its "unknown flag raises" / "unparseable value raises" discipline is exactly right for a 5-year system. Left alone.
- `dry_run.py` — correct for its stated purpose (stub validation, not a production code path).

## Real weaknesses found

### 1. The truth model is inconsistently applied (schema)
`PerformanceSnapshot` pairs a `DataState` with exactly 3 of its 11 numeric fields (`views`, `shown_in_feed`, `viewed_vs_swiped`) via `_require_state_pair`. The other 8 (`average_view_duration`, `average_percentage_viewed`, `completion_rate`, `estimated_rewatch_rate`, `likes`, `comments`, `shares`, `subscribers_gained`) are bare `Optional[float]`/`Optional[int]` with **no state tracking at all** — a silent regression to exactly the "unlabeled number" problem the whole schema exists to prevent, just for the fields that weren't in the original mission's explicit example list. **Fixed in Phase 2** with a single reusable `MetricValue` wrapper applied uniformly.

### 2. Channel configuration is scattered across 4 files (hidden coupling)
Adding a 4th channel today requires touching: `schema.py` (the `Literal["finance","tech","luxury"]` type), `topics.py` (`DEFAULT_WEIGHTS`), `visual.py` (`CHANNEL_ALLOWED_MEDIA`), and `quality_gate.py` (`CHANNEL_MIN_SCENES`) — four independent dicts that must all be kept in sync by hand, with nothing enforcing consistency between them. This directly fails the Phase 12 test ("can new channels be added easily?"). **Not fixed in this pass** — flagged as the single highest-value follow-up (a `ChannelRegistry` consolidating all four), deliberately not built now because doing it safely means touching every existing module's channel-lookup call sites, which risks exactly the "unnecessary complexity from a rewrite" this mission prohibits. Documented as a recommendation in this file rather than executed.

### 3. `recent_topic_similarity` is a value the caller must magically already know
`TopicCandidate.recent_topic_similarity` is used by `check_topic_cooldown()` to decide whether a same-cluster topic is "materially different enough" to bypass cooldown — but **nothing in the codebase actually computes this value**. It's set by hand in every test and in `dry_run.py`. This is an incomplete implementation, not a bug in what exists. **Fixed in Phase 2/3 scope** with a deterministic, free (no-embedding-required) baseline: Jaccard similarity over normalized topic-text keywords, with embedding-based similarity documented as a future upgrade once a provider is chosen.

### 4. Perceptual-hash duplicate detection is O(n) per check, unindexed
`check_for_duplicate()` requires the caller to pass in the full asset history for a channel and does a linear scan comparing Hamming distances. Fine at today's scale (tens to low hundreds of assets/channel); a real bottleneck at 5-year scale (thousands of assets/channel, checked on every new scene). **Not fixed in this pass** — documented in Phase 6/10 review below as the concrete scaling recommendation, since an LSH/approximate-nearest-neighbor index is a meaningful new subsystem, not a hardening tweak, and should be sized against real asset volume once V2 is actually live rather than built speculatively now.

### 5. `hamming_distance()` doesn't validate hash shape
`int(hash_a, 16) ^ int(hash_b, 16)` silently "succeeds" (produces a number) even if `hash_a` and `hash_b` are different bit-lengths — which should never happen given a single hash algorithm, but nothing enforces it, so a future second hash algorithm (or a corrupted stored hash) would produce a meaningless-but-uncaught result instead of a clear error. **Fixed in Phase 2** as a small, safe, additive validation.

### 6. Storage queries are unbounded and unpaginated
`get_performance_history()` and every `find_assets_by_*`/`query_videos()` call fetch the entire result set with no limit/pagination. Not wrong today; a real problem once a channel has years of history. **Documented in Phase 10 review**, not built now — adding pagination to a `StorageAdapter` protocol that's already got 189 passing tests against its current shape is exactly the kind of change that should be driven by real observed volume, not spec-time guessing.

### 7. No effect-size requirement in experiment promotion (statistics)
`decide_experiment_outcome()` promotes on `p < alpha` alone. With enough samples, a practically meaningless difference becomes "significant." **Fixed in Phase 3** — promotion now requires significance AND a minimum relative effect size.

### 8. No idempotency concept anywhere
Confirmed absent, not partially built: no `idempotency_key`, no upload-intent record, no reconciliation logic. **Built in Phase 5.**

### 9. Retry backoff has no jitter
`OpenAIScriptProvider`'s `time.sleep(2 ** attempt)` is correct exponential backoff but could cause synchronized retries across the 3 parallel channel jobs if OpenAI has a transient outage at exactly the moment all 3 jobs happen to be retrying. **Fixed in Phase 2/5 scope** as a one-line addition (small random jitter), since it's low-risk and directly serves reliability without touching working logic.

## Testing blind spots identified
- No test exercises `schema_version` for anything — it's currently decorative.
- No test covers a hash-length mismatch in `hamming_distance()`.
- No test covers concurrent/duplicate upload attempts (idempotency didn't exist to test).
- No test computes `recent_topic_similarity` from real text (it was always hand-supplied).

All four are addressed by the Phase 2/3/5 work below, with new tests, not just new code.
