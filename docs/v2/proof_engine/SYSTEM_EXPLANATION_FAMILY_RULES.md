# System Explanation Family Rules

**Origin:** NDCH Proof Engine bank-interest pilot correction mission (2026-07-20). The first `se_how_banks_make_money` render described the traditional deposit-multiplier story ("you deposit $10,000 → the bank lends $9,000 of it → the bank keeps $490") as if it were a literal description of modern bank lending, and labeled the result as something the bank "keeps" — reading as final profit. Both are real, confirmed factual/editorial defects, not visual ones. These rules exist so that mistake — and its general shape, not just this one topic — doesn't recur in future System Explanation videos, across Finance, Tech, and Luxury.

The machine-readable form of the stage-category and simplification-classification rules below lives alongside the family's own configuration in `youtube/v2/visual_director.py`'s `TEMPLATE_FAMILIES["SYSTEM_EXPLANATION"]["family_rules"]` — this document is the human-readable rationale for that data, not a separate enforcement mechanism.

## 1. Required stage categories

A System Explanation video's diagram must show, across its beats:

1. **Inputs** — what enters the system (e.g., deposits, other funding).
2. **Mechanism** — how the system combines/processes those inputs (e.g., a funding pool feeding loans).
3. **Constraints or transformation** — what limits or shapes the mechanism (e.g., risk and regulatory limits) — this is the category most often skipped, and skipping it is exactly what produces a "direct transfer" misreading.
4. **Outputs** — what the system produces (e.g., loans, the rate spread).
5. **Implication** — why it matters to the viewer, stated broadly enough not to overclaim (e.g., "one major way banks generate revenue," not "the only way").

The diagram must represent this causal structure — it may not merely decorate narration with unrelated visuals while the script does all the actual explaining.

## 2. Simplification discipline

Every simplification a System Explanation script or graphic makes must fall into one of three classes:

| Class | Definition | Example (banking pilot) |
|---|---|---|
| **Harmless abstraction** | Omits detail without changing what a viewer would correctly conclude. | Not naming every funding source a bank uses — "other funding and capital" stands in for it without asserting anything false. |
| **Qualified approximation** | Simplifies a real mechanism, paired with an explicit qualifier so the viewer knows it's illustrative. | The $10,000/0.5%/6%/$490 arithmetic — real math, explicitly framed as "a simplified illustrative example," with "actual rates vary by bank and account type." |
| **Prohibited distortion** | Would leave a viewer with a materially false belief about how the system works. | "Your $10,000 deposit directly becomes a $9,000 loan" — implies 1:1 fund-tracing and ignores the entire funding-pool/regulatory-constraint layer. Never permitted, regardless of how much clearer it would make the Short. |

A script-evidence alignment check cannot fully automate this classification (it's an editorial judgment), but `canonical_evidence.py`'s `prohibited_claims` field is where a topic's own known prohibited-distortion phrasings are enumerated and — as of this mission — actually enforced against generated script text (`extract_prohibited_claim_hits`), not just shown to the script-writing LLM as an instruction.

## 3. Required distinctions

System Explanation videos must distinguish the following pairs whenever the topic touches them, in narration or on-screen labeling:

- **Revenue from profit** — a computed spread/margin is not automatically what the entity keeps after costs.
- **Correlation from causation** — a system diagram implies "this causes that" more strongly than prose does; don't draw an arrow the evidence doesn't support.
- **Input from funding** — an input feeding a system is not the same as that system consuming it 1:1 (a deposit funds a bank; it doesn't map to one specific loan).
- **Gross from net** — a computed gross figure (e.g., gross interest spread) is not a net/final figure unless the video also computes and cites the deductions, which it should not do without a canonical evidence source for them.
- **Example from guarantee** — an illustrative number is not a promise of that outcome; required qualifier language must accompany it.

## 4. Architectural constraints (unchanged from NDCH_PROOF_ENGINE_V1.md)

- The proof family must support Finance, Tech, and Luxury without requiring a new compositor — the linear-flow-chain scoping (`render_hook_reveal_clip()` reused unchanged) established in `NDCH_PROOF_ENGINE_V1.md` §3 still holds; these rules govern the *content* validity of what fills that chain, not its rendering.
- Topic-specific logic belongs in evidence (`evidence.py`) and configuration (`canonical_evidence.py`'s per-topic contract branches, `finance_graphics.py`'s per-topic stage-text functions) — never hardcoded into `live_generation.py`'s renderer-dispatch branches or the compositor itself.
