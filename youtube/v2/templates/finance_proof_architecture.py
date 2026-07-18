"""
youtube/v2/templates/finance_proof_architecture.py

Machine-readable companion to docs/v2/finance/FINANCE_PROOF_ARCHITECTURE.md
and docs/v2/finance/FINANCE_FORMAT_COMPARISON.md (2026-07-18 Proof
Architecture mission). Encodes the six Finance proof families, the
reusable visual-module catalog, and Decision Comparison's scene grammar
as importable, introspectable structures.

This is a config/documentation module, not a new rendering system — it
mirrors the same convention as finance_master_v1.py (that module covers
the LOCKED Calculation-only template; this one covers the broader,
still-evolving proof-family architecture surrounding it). Only
Calculation and Decision Comparison have real implementations as of
this pass; the other four families are documented/encoded for future
work, not built now.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ImplementationStatus(str, Enum):
    LOCKED = "locked"                # Calculation — validated, not being redesigned
    IMPLEMENTED = "implemented"      # has real render code + at least one validated topic
    SELECTED = "selected"            # chosen for this phase's implementation, in progress
    DOCUMENTED = "documented"        # architecture defined, no render code yet


@dataclass(frozen=True)
class ProofFamily:
    key: str
    label: str
    status: ImplementationStatus
    proof_mechanisms: tuple[str, ...]
    visual_modules: tuple[str, ...]  # keys into VISUAL_MODULES
    cross_channel_notes: str


PROOF_FAMILIES: dict[str, ProofFamily] = {
    "calculation": ProofFamily(
        key="calculation", label="Calculation", status=ImplementationStatus.LOCKED,
        proof_mechanisms=("counters", "equations", "cumulative timelines", "contribution vs growth"),
        visual_modules=("equation_reveal", "payoff_card"),
        cross_channel_notes="Finance-specific math; least cross-channel-portable of the six.",
    ),
    "decision_comparison": ProofFamily(
        key="decision_comparison", label="Decision Comparison", status=ImplementationStatus.SELECTED,
        proof_mechanisms=("side-by-side comparison", "cumulative cost lines", "break-even point", "criteria matrix"),
        visual_modules=("comparison_panel", "cumulative_cost_line", "break_even_marker", "criteria_matrix", "payoff_card"),
        cross_channel_notes="Tech: buy vs subscribe. Luxury: lease vs own. Same visual grammar, different labels.",
    ),
    "system_explanation": ProofFamily(
        key="system_explanation", label="System Explanation", status=ImplementationStatus.DOCUMENTED,
        proof_mechanisms=("flow diagrams", "nodes and connections", "inputs and outputs", "feedback loops"),
        visual_modules=("flow_node", "process_arrow", "input_output_block"),
        cross_channel_notes="Tech: how an AI agent completes a workflow. Luxury: scarcity/manufacturing/distribution economics.",
    ),
    "risk_and_protection": ProofFamily(
        key="risk_and_protection", label="Risk and Protection", status=ImplementationStatus.DOCUMENTED,
        proof_mechanisms=("exposure maps", "failure chains", "probability vs impact", "protection layers"),
        visual_modules=("risk_heatmap", "protection_layer_stack"),
        cross_channel_notes="Tech: privacy/vendor lock-in/security risk. Luxury: depreciation/authenticity/resale risk.",
    ),
    "behavioral_finance": ProofFamily(
        key="behavioral_finance", label="Behavioral Finance", status=ImplementationStatus.DOCUMENTED,
        proof_mechanisms=("decision trees", "behavioral loops", "before/after framing"),
        visual_modules=("behavioral_loop", "scenario_branch", "decision_condition_card"),
        cross_channel_notes="Tech: novelty bias/tool-chasing. Luxury: signaling/prestige pricing.",
    ),
    "ownership_and_wealth": ProofFamily(
        key="ownership_and_wealth", label="Ownership and Wealth", status=ImplementationStatus.DOCUMENTED,
        proof_mechanisms=("ownership trees", "cash-flow maps", "capital compounding"),
        visual_modules=("ownership_tree", "cash_flow_path"),
        cross_channel_notes="Tech: platform ownership/software economics. Luxury: asset scarcity/provenance/resale.",
    ),
}

# Explicit ranking from FINANCE_FORMAT_COMPARISON.md's Phase 1 comparison —
# Calculation excluded (locked, not re-ranked).
UNVALIDATED_FAMILY_RANKING: tuple[str, ...] = (
    "decision_comparison",       # 1 -- selected
    "system_explanation",        # 2
    "risk_and_protection",       # 3
    "ownership_and_wealth",      # 4
    "behavioral_finance",        # 5
)


@dataclass(frozen=True)
class VisualModule:
    key: str
    label: str
    status: ImplementationStatus
    supported_families: tuple[str, ...]
    required_inputs: tuple[str, ...]
    prohibited_misuse: str


VISUAL_MODULES: dict[str, VisualModule] = {
    "equation_reveal": VisualModule(
        key="equation_reveal", label="Equation Reveal", status=ImplementationStatus.LOCKED,
        supported_families=("calculation",),
        required_inputs=("contributions_end_value", "growth_label", "end_value"),
        prohibited_misuse="Never used outside Calculation -- other families' proof does not reduce to one running total.",
    ),
    "comparison_panel": VisualModule(
        key="comparison_panel", label="Side-by-Side Comparison Panel", status=ImplementationStatus.SELECTED,
        supported_families=("decision_comparison", "ownership_and_wealth"),
        required_inputs=("option_a_label", "option_a_value", "option_b_label", "option_b_value", "winner"),
        prohibited_misuse="Never used to compare more than 2 options (that's Criteria Matrix's job); never one side unvalidated.",
    ),
    "cumulative_cost_line": VisualModule(
        key="cumulative_cost_line", label="Cumulative Cost Line", status=ImplementationStatus.SELECTED,
        supported_families=("decision_comparison",),
        required_inputs=("option_a_series", "option_b_series", "x_label", "y_label"),
        prohibited_misuse="Never used for a single series; never smoothed in a way that misrepresents real computed points.",
    ),
    "break_even_marker": VisualModule(
        key="break_even_marker", label="Break-Even Marker", status=ImplementationStatus.SELECTED,
        supported_families=("decision_comparison",),
        required_inputs=("crossover_x", "crossover_label"),
        prohibited_misuse="Never shown when there is no real crossover -- must not be faked.",
    ),
    "criteria_matrix": VisualModule(
        key="criteria_matrix", label="Criteria Matrix", status=ImplementationStatus.DOCUMENTED,
        supported_families=("decision_comparison",),
        required_inputs=("rows",),  # list of (criterion, option_a_value, option_b_value)
        prohibited_misuse="Never more than ~5 rows; never implies a qualitative judgment is a hard number.",
    ),
    "decision_condition_card": VisualModule(
        key="decision_condition_card", label="Decision-Condition Card", status=ImplementationStatus.DOCUMENTED,
        supported_families=("decision_comparison", "behavioral_finance"),
        required_inputs=("condition_text",),
        prohibited_misuse="Condition stated must be what the actual computed numbers support, not a generic rule of thumb.",
    ),
    "flow_node": VisualModule(
        key="flow_node", label="Flow Node", status=ImplementationStatus.DOCUMENTED,
        supported_families=("system_explanation",),
        required_inputs=("node_label",),
        prohibited_misuse="Requires a real layout strategy before use -- not parametric across arbitrary topics yet.",
    ),
    "process_arrow": VisualModule(
        key="process_arrow", label="Process Arrow", status=ImplementationStatus.DOCUMENTED,
        supported_families=("system_explanation",),
        required_inputs=("from_node", "to_node"),
        prohibited_misuse="Same layout caveat as flow_node.",
    ),
    "input_output_block": VisualModule(
        key="input_output_block", label="Input-Output Block", status=ImplementationStatus.DOCUMENTED,
        supported_families=("system_explanation",),
        required_inputs=("inputs", "outputs"),
        prohibited_misuse="Same layout caveat as flow_node.",
    ),
    "risk_heatmap": VisualModule(
        key="risk_heatmap", label="Risk Heatmap", status=ImplementationStatus.DOCUMENTED,
        supported_families=("risk_and_protection",),
        required_inputs=("probability", "impact"),
        prohibited_misuse="Needs a new color-scale system beyond the locked palette -- not yet designed.",
    ),
    "protection_layer_stack": VisualModule(
        key="protection_layer_stack", label="Protection-Layer Stack", status=ImplementationStatus.DOCUMENTED,
        supported_families=("risk_and_protection",),
        required_inputs=("layers",),
        prohibited_misuse="Same color-scale caveat as risk_heatmap.",
    ),
    "ownership_tree": VisualModule(
        key="ownership_tree", label="Ownership Tree", status=ImplementationStatus.DOCUMENTED,
        supported_families=("ownership_and_wealth",),
        required_inputs=("tree_structure",),
        prohibited_misuse="Same layout caveat as flow_node.",
    ),
    "cash_flow_path": VisualModule(
        key="cash_flow_path", label="Cash-Flow Path", status=ImplementationStatus.DOCUMENTED,
        supported_families=("ownership_and_wealth",),
        required_inputs=("flow_steps",),
        prohibited_misuse="Same layout caveat as flow_node.",
    ),
    "behavioral_loop": VisualModule(
        key="behavioral_loop", label="Behavioral Loop", status=ImplementationStatus.DOCUMENTED,
        supported_families=("behavioral_finance",),
        required_inputs=("trigger", "action", "consequence"),
        prohibited_misuse="Claims must be citable, not asserted as universal ('everyone does this').",
    ),
    "scenario_branch": VisualModule(
        key="scenario_branch", label="Scenario Branch", status=ImplementationStatus.DOCUMENTED,
        supported_families=("behavioral_finance",),
        required_inputs=("condition", "branch_a", "branch_b"),
        prohibited_misuse="Same citability caveat as behavioral_loop.",
    ),
    "payoff_card": VisualModule(
        key="payoff_card", label="Payoff Card", status=ImplementationStatus.IMPLEMENTED,
        supported_families=tuple(PROOF_FAMILIES.keys()),  # family-agnostic by construction
        required_inputs=("stages",),
        prohibited_misuse="None family-specific -- already generic (render_hook_reveal_clip).",
    ),
    "attention_reset_scene": VisualModule(
        key="attention_reset_scene", label="Attention-Reset Scene", status=ImplementationStatus.IMPLEMENTED,
        supported_families=tuple(PROOF_FAMILIES.keys()),
        required_inputs=(),
        prohibited_misuse="Must never reuse the proof scene's own background (see background_asset_repetition check).",
    ),
    "brand_close_scene": VisualModule(
        key="brand_close_scene", label="Brand-Close Scene", status=ImplementationStatus.IMPLEMENTED,
        supported_families=tuple(PROOF_FAMILIES.keys()),
        required_inputs=(),
        prohibited_misuse="No captions underneath (see captions_stop_before_brand_card check).",
    ),
}


@dataclass(frozen=True)
class SceneGrammarBeat:
    beat: str
    content: str
    media_type: str


DECISION_COMPARISON_SCENE_GRAMMAR: tuple[SceneGrammarBeat, ...] = (
    SceneGrammarBeat("hook", "States the two options and the tension", "motion_graphic"),
    SceneGrammarBeat("proof", "Comparison panel + cumulative cost line + break-even marker", "motion_graphic"),
    SceneGrammarBeat("attention_reset", "Genuinely different, text-agnostic footage", "licensed_stock"),
    SceneGrammarBeat("explanation", "What the break-even point means practically", "licensed_stock"),
    SceneGrammarBeat("payoff", "Payoff card restates the 'better when' conclusion", "motion_graphic"),
    SceneGrammarBeat("brand_close", "Unchanged standalone identity card", "motion_graphic"),
)
