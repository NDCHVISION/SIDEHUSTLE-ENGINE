# Finance Controlled Queue v1 (Design Only — Not Activated)

Justified per the mission's own gate: all six promoted exemplars reach at least **FINAL-RENDER CANDIDATE** (see `FINANCE_PRODUCTION_READINESS.md`). This document designs a controlled queue for eventually scheduling among them and their future siblings. **Nothing in this document is wired to any scheduler, cron job, or automated trigger — it is a specification, not running code.**

## Topic selection rules

1. A topic is eligible for a queue slot only if `build_canonical_evidence_contract(topic_id)` returns non-`None` — the same gate the Quality Gate's `canonical_evidence_contract_present` check already enforces. No topic without real backing evidence is ever eligible, mirroring the "never fabricate" contract every `*_spec_for_topic()` function in this codebase already follows.
2. Among eligible topics, exclude any that violate the hook-cooldown window (`youtube/v2/topics.py::check_hook_cooldown`, 14-day default) or asset-cooldown window (`storage.py`'s `AssetRecord.cooldown_until`/`use_count` logic, already real and tested).
3. Among the remaining eligible, cooldown-clear topics, prefer (in order): (a) a topic from a proof family not used in the last N slots (family rotation, below), (b) a topic using a grammar not used in the last N slots within its family (grammar rotation, below), (c) higher `topics.py::score_candidate()` score.

## Proof-family rotation

Target distribution across any 7-slot window (roughly a week at 1/day): no more than 3 slots from any single family, at least 1 slot from each of the 3 currently-implemented families when the eligible pool supports it. This is a soft preference, not a hard requirement — rule 4 below (empty-slot refusal) always wins over forcing a rotation the eligible pool can't actually support.

## Grammar rotation (new this mission)

Within Calculation and Decision Comparison specifically (the two families that now have 2 grammars each), no more than 2 consecutive slots from the same family should use the same grammar. Concretely: after `calc_mortgage_amortization` (curve grammar), the next Calculation slot should prefer `compound_100mo_20yr` or `calc_compound_growth_variant_roth`-style topics (equation grammar) over another curve-grammar topic, if both are eligible and cooldown-clear. System Explanation has only one grammar today — no rotation rule applies to it yet.

## Cooldown windows

- **Topic cooldown:** `topics.py::check_topic_cooldown` — reuses existing, tested infrastructure. No new window value introduced by this mission.
- **Hook cooldown:** 14-day default (`check_hook_cooldown`), unchanged.
- **Asset cooldown:** `storage.py`'s existing `_ASSET_REUSE_MAX_COUNT`/`_ASSET_REUSE_WINDOW_DAYS` logic (already exercised by this mission's own fast-preview runs), unchanged.
- **Grammar cooldown (new):** not a hard window — expressed as the soft rotation preference above, since only 2 grammars exist per family today; a hard cooldown would over-constrain a still-small pool.

## Evidence freshness checks

Every promoted topic's `CanonicalEvidenceContract` carries a `generated_at` timestamp and an `evidence_hash`. Before a slot renders, the queue design requires re-confirming the contract's `evidence_hash` still matches a fresh call to `build_canonical_evidence_contract(topic_id)` — catching the case where a future code change silently altered a topic's real computed values (e.g., a math bug in `evidence.py`) between when the topic was queued and when it renders. This reuses the existing hash mechanism (`compute_evidence_hash`), not a new one.

For the two time-sensitive exemplars flagged in the original capability audit's topic universe (none of the six promoted exemplars are flagged non-evergreen, confirmed against `finance_topic_universe.json` — this rule exists for future queue entries, not a gap in the current six), a queue slot additionally requires a `not evergreen` flag check against the topic universe before scheduling, per `FINANCE_CAPACITY_MODEL.md`'s existing evergreen/time-sensitive distinction.

## Manual-review checkpoints

Per this whole engagement's established, repeatedly-reinforced practice (never trust automated Quality Gate output alone): every queue slot's render requires a human manual-review sign-off before it is considered complete, regardless of Quality Gate pass status. The queue design records this as a required state transition (`rendered` → `pending_manual_review` → `approved`/`rejected`), not an optional step — a slot cannot reach `approved` status through automation alone. This is not a new policy this document invents; it is the existing practice, made explicit as a queue state.

## Refusal behavior (the mission's required law)

**A publishing slot may remain empty if no candidate clears the gate.** Concretely: if, after applying rules 1-3 above, zero topics remain eligible and cooldown-clear for a scheduled slot, the slot is skipped — never filled by relaxing a cooldown or evidence-contract requirement to force a fill. This mirrors `live_run.py`'s existing `sys.exit(1)` behavior on a reject-severity Quality Gate failure (verified in code during the capability audit) — the queue design extends that same discipline one level earlier, before a render is even attempted.

## Maximum daily volume

**1 per day**, matching this mission's evidence-based readiness classification (`FINANCE_PRODUCTION_READINESS.md`) — not the mission's ceiling of "controlled 3 per day," which this document does not claim readiness for. Revisiting this number requires re-running the readiness classification with updated topic-runway and rejection-rate data, not just updating this document in isolation.

## Fallback when fewer candidates pass

If the eligible pool for a scheduled slot is empty (rule 4), the queue design specifies: log the empty-slot event with the reason (which rule excluded every candidate), do not retry within the same day, do not lower any threshold automatically. A human operator reviewing the log can choose to manually promote a new topic (writing a real evidence contract, per the process this mission's own six exemplars followed) to expand the eligible pool for future slots — the system itself never does this automatically.

## Analytics fields to capture

Per slot attempt (filled or empty): `slot_date`, `eligible_topic_count`, `selected_topic_id` (or `null` if empty), `selection_reason` (which rule decided it), `proof_family`, `grammar_id`, `evidence_hash`, `quality_gate_passed`, `manual_review_status`, `render_cost_usd`, `render_time_seconds`, `rejection_reason` (if applicable). This extends the existing analytics fields this codebase already tracks per real render (cost, duration, Quality Gate result) with the new grammar/rotation-specific fields this mission introduces.
