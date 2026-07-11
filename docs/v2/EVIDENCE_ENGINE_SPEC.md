# Evidence Engine Spec

Sits between the Topic & Format Engine and the Scene Planner ([EXECUTIVE_ARCHITECTURE.md](EXECUTIVE_ARCHITECTURE.md) diagram). **The proof shapes the script — the script is never written first and decorated with loosely related footage afterward.**

## Why this is the highest-leverage new component

Confirmed directly in this session ([CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §1): `PERPLEXITY_API_KEY` has never been configured, so `research_topic()` has returned an empty string on every single production run since launch. **Every script in the current 276-video catalog was written with zero external fact-grounding.** This isn't a quality-tuning problem, it's a structural gap — the Evidence Engine exists to close it using resources already funded, not to restore a Perplexity dependency that was never actually paid for.

## Output per video

```python
@dataclass
class EvidenceBrief:
    video_id: str
    central_question: str
    core_claim: str
    evidence_required: list[str]
    evidence_found: list[EvidenceItem]
    source_quality: Literal["computed", "verifiable_public_fact", "unverified", "insufficient"]
    calculations: list[Calculation]         # Finance
    demonstration_requirements: list[str]   # Tech
    uncertainty: list[str]
    prohibited_overclaims: list[str]
    validation_status: Literal["passed", "revise_required", "refused"]
    validation_notes: str
```

## Per-channel validation (implemented, testable — `youtube/v2/evidence.py`)

### Finance: validate calculations
This is the one channel where "evidence" can be verified with zero external API calls — it's arithmetic. `youtube/v2/evidence.py` ships real, working calculators for the claim types Finance's formats actually need:
- Compound interest / investment growth (`compound_growth()`)
- Loan/mortgage amortization (`loan_payment()`, `total_interest_paid()`)
- Simple comparison math (`percentage_difference()`, `time_to_reach_target()`)

A script claim like *"$100/month invested for 20 years at 7% becomes $52,093"* is checked by actually running `compound_growth(100, 0.07, 20, monthly=True)` and comparing to the claimed figure within a configurable tolerance (default 2%, since scripts round for readability). **A claim that fails this check is refused, not softened** — the pipeline halts that video rather than publishing an incorrect number, per the "must refuse or revise unsupported content" requirement and "no financial guarantees" prohibition.

### Tech: validate the tool can actually perform the demonstrated task
Cannot be fully automated without actually running the tool (out of scope for static validation), so this channel's Evidence Engine step produces a **demonstration requirement checklist** instead of a pass/fail calculation: the specific input, the specific expected output, and the specific claim being made, all of which the Scene Planner ([SCENE_PLANNER_SPEC.md](SCENE_PLANNER_SPEC.md)) must satisfy with an actual screen recording — enforced downstream by the Quality Gate's "script and evidence aligned" + "hook and first frame aligned" checks, not by the Evidence Engine itself. This directly targets the audit's finding that Tech's scripts frequently claim a capability with zero visible proof.

### Luxury: validate prices, materials, engineering, production, scarcity, historical claims
Structured as citation requirements rather than computation (these are real-world facts, not arithmetic): every specific number (a price, a production quantity, a historical date) in the script must have an attached `source` field in `evidence_found`. `source_quality` defaults to `unverified` unless a specific, checkable source is attached — `unverified` claims are allowed through only for genuinely subjective/descriptive content (craftsmanship description, design philosophy), never for a hard number. This is the direct fix for the current system's vague, uncited claims like "true luxury doesn't need flashy logos."

## Anti-fabrication rules (enforced across all channels)
The system must refuse or revise content that fabricates: statistics, prices, product capabilities, returns, quotes, legal claims, medical claims, financial guarantees. Implementation: a keyword/pattern scanner (`youtube/v2/evidence.py`'s `scan_for_overclaims()`) flags absolutist/guarantee language ("guaranteed," "will definitely," "risk-free," "always works") for mandatory human review even if the Quality Gate would otherwise pass the video — these phrases are exactly the kind of "financial guarantees" and unsupported claims the mission explicitly prohibits, and they're cheap to catch with a static scan before any generation cost is spent.

## What requires an LLM call (not implemented as static code)
Generating the `central_question`, `core_claim`, and initial `evidence_required` list from a scored topic candidate requires an LLM (OpenAI, already funded) — this is genuinely generative and isn't faked here. The validation layer above is what's real and deterministic; the brief-generation layer is a documented prompt contract (`EVIDENCE_BRIEF_PROMPT` in `youtube/v2/evidence.py`) that the ScriptProvider adapter ([V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md)) calls.
