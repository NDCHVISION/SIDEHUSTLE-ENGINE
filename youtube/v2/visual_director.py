"""
youtube/v2/visual_director.py
Phase 9 revision (docs/v2/VISUAL_SOURCING_POLICY.md): the Director —
scene-by-scene visual source selection. Restores free-footage sourcing as
a controlled, ranked option alongside real motion graphics, correcting an
earlier over-correction that forced every scene of a Finance video with a
real graphic template into motion_graphics only, silently dropping free
footage entirely.

Scoped strictly to what actually exists in this codebase today. The
Director selects from exactly two real sources and their combination:
  - "motion_graphics" — youtube/v2/finance_graphics.py's real,
    code-generated counter/label clips.
  - "free_footage"    — the existing Pexels-first, Pixabay-fallback
    pipeline (youtube/fetch_footage.py), unchanged.
  - "hybrid"           — different scenes within one video drawn from
    different sources (the only form of "hybrid" the current renderer
    supports — generate_video.py concatenates whole clips, it does not
    composite multiple sources within a single scene; see
    docs/v2/VISUAL_SOURCING_POLICY.md for that limitation stated plainly).

Deliberately NOT included: any "internal asset library" concept. No
directory, env var, schema field, or lookup path for one exists anywhere
in this module or the codebase — that was explicitly deferred, not
approved, and must be introduced later as its own separate change if and
when such a library actually exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

VisualSource = str  # "motion_graphics" | "free_footage" | "hybrid" — no other values

# ---------------------------------------------------------------------------
# Exclusion terms — content this policy explicitly does not want, even if a
# search API technically returns it as "relevant." Applied to search-query
# construction (never issue a query built from these terms) and, where the
# provider gives per-clip tag data, to reactive filtering — see
# fetch_footage.py's search_footage_with_provenance().
# ---------------------------------------------------------------------------

# Compound-growth / general Finance "gradual accumulation" content should
# never reach for market-trading iconography or lifestyle clichés — the
# whole point of the generated counter is to BE the financial content;
# footage exists only for human/temporal context around it.
FINANCE_GROWTH_EXCLUDED_TERMS: list[str] = [
    "trader", "traders", "trading floor", "stock exchange",
    "crypto", "cryptocurrency", "bitcoin",
    "cash rain", "money rain", "throwing cash", "money falling",
    "luxury car", "sports car", "supercar",
    "candlestick chart", "stock chart", "stock ticker",
    "motivational", "hustle", "grind", "success mindset",
]


@dataclass
class VisualSourceStrategy:
    scene_purpose: str
    primary_source: VisualSource
    secondary_source: Optional[VisualSource]
    fallback_source: Optional[VisualSource]
    search_intent: str
    search_queries: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    ranking_criteria: list[str] = field(default_factory=list)
    cache_policy: str = "not cached — fetched fresh per generation; no cross-video reuse tracking implemented yet"

    def as_dict(self) -> dict:
        return {
            "scene_purpose": self.scene_purpose,
            "primary_source": self.primary_source,
            "secondary_source": self.secondary_source,
            "fallback_source": self.fallback_source,
            "search_intent": self.search_intent,
            "search_queries": list(self.search_queries),
            "exclusions": list(self.exclusions),
            "ranking_criteria": list(self.ranking_criteria),
            "cache_policy": self.cache_policy,
        }


# Search queries expressing the wanted concepts for the compound-growth
# reel's footage-eligible scenes — time, repetition, patience, gradual
# accumulation, long-term construction. Never a finance/market term; the
# generated counter already carries all financial content.
_GROWTH_CONTEXT_QUERIES = [
    "time lapse seasons changing",
    "plant growing time lapse",
    "coins filling jar over time",
    "construction building progress time lapse",
    "patient waiting quiet moment",
    "sunrise time lapse slow",
    "tree growing time lapse",
    "hourglass sand falling",
]

_RANKING_CRITERIA_FREE_FOOTAGE = [
    "adds human or temporal context (not decoration)",
    "vertical or crop-safe framing for 9:16 output",
    "not repeated elsewhere in this same video",
    "not generic filler unrelated to the specific claim",
    "no financial-market or lifestyle-cliché imagery",
]


def direct_scene_visual_source(
    channel: str,
    purpose: str,
    topic_id: str,
    has_real_graphic_template: bool,
) -> VisualSourceStrategy:
    """
    The Director: decides, per scene, which real source(s) should supply
    its visual — never forcing every scene in a video to the same source
    type. Scoped to Finance's real counter-graphic topics for the
    source-diversity logic described in docs/v2/VISUAL_SOURCING_POLICY.md;
    every other case (non-Finance channels, Finance topics without a real
    template) keeps the existing free_footage-only behavior, formalized
    into a VisualSourceStrategy for consistent reporting rather than left
    as an implicit default.
    """
    if channel == "finance" and has_real_graphic_template and purpose == "proof":
        # The generated counter IS the explanatory content for this beat —
        # preserved as the primary layer, never replaced by footage.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent="n/a — this beat's content is the generated calculation itself",
            ranking_criteria=["mathematical correctness", "text-safe layout (caption-zone clearance)"],
            cache_policy="not applicable — rendered fresh from evidence.py's computed value each time",
        )

    if channel == "finance" and has_real_graphic_template:
        # hook / explanation beats: real free footage for human/temporal
        # context, falling back to reusing the real counter graphic (never
        # a generic/unrelated substitute) if footage search comes up empty
        # or every candidate gets excluded.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="free_footage",
            secondary_source="motion_graphics",
            fallback_source=None,
            search_intent=(
                "convey time, repetition, patience, gradual accumulation, or "
                "long-term construction — human/temporal context around the "
                "generated calculation, never a substitute for it"
            ),
            search_queries=list(_GROWTH_CONTEXT_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=list(_RANKING_CRITERIA_FREE_FOOTAGE),
            cache_policy="not cached — fetched fresh per generation; no cross-video reuse tracking implemented yet",
        )

    # Every other case: unchanged default (matches this pipeline's existing
    # behavior for Tech/Luxury and for Finance topics with no real
    # graphic template yet) — free footage only, no motion-graphics
    # fallback since none exists for this topic.
    return VisualSourceStrategy(
        scene_purpose=purpose,
        primary_source="free_footage",
        secondary_source=None,
        fallback_source=None,
        search_intent=f"visually relevant footage for this {channel} scene's subject",
        ranking_criteria=list(_RANKING_CRITERIA_FREE_FOOTAGE),
    )
