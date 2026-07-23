# Description and Metadata Policy — Growth-First

Phase 5 of the integration/parity pass. Governs what a video's title, description, tags, and end-of-video CTA are allowed to contain while `monetization_mode="growth_priority"` (the system default — see [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md)).

## Principle
A video must stand on its own. A viewer who never clicks anything, never visits a link, and never subscribes should still walk away having gotten the full value the title promised. The CTA is a bonus ask on top of value already delivered, never a precondition for it.

## What generated description/metadata may contain during Stage A/B
- A clear, accurate summary of the video's actual content (no clickbait beyond what `title_quality` already rejects — see [`QUALITY_GATE_SPEC.md`](QUALITY_GATE_SPEC.md) check #17).
- Relevant tags describing the topic.
- Exactly one of: a subscribe CTA, or no CTA at all (`cta_type` ∈ `{"subscribe", "none"}`).
- Timestamps/chapters if the format supports them.

## What generated description/metadata may NOT contain during Stage A/B
- Any affiliate CTA or referral URL (`cta_type == "affiliate"` is rejected by Quality Gate check #10, `no_forced_affiliate_mismatch`, unless `AFFILIATE_CTA_ENABLED=true` — currently always `false` in every environment).
- A generic company homepage URL inserted in place of a referral link (this is never a valid substitution — see `get_verified_referral_url()` in `youtube/v2/affiliates.py`, which returns `None` rather than falling back).
- An affiliate disclosure when no affiliate relationship is actually being used (`affiliate_requires_disclosure()` returns `False` whenever there's no real referral URL in play — a disclosure with nothing to disclose is confusing, not honest).
- Any URL at all beyond what `strip_affiliate_metadata_for_growth_mode()` leaves behind (it strips every `https?://` match from title/description/script/cta/hook fields — see `youtube/v2/affiliates.py`).

## Example CTAs per channel (subscribe-only, no affiliate content)

**Finance** (channel_id `"finance"`, calculation-driven, evidence-type `"calculation"`):
> "If numbers like this changed how you think about money, subscribe — we run one of these every week."

**Tech** (channel_id `"tech"`, demonstration-driven, evidence-type `"demonstration"`):
> "Follow for more real hands-on tests like this one — no sponsored takes, just what actually happened."

**Luxury** (channel_id `"luxury"`, factual-claim-driven, evidence-type `"factual_claim"`):
> "Subscribe if you want more of these — new one drops every few days."

Each is: channel-voice-appropriate, makes no product recommendation, contains no link, and asks for exactly one thing (subscribe). `cta_type="none"` (no CTA line at all) is equally valid and used when a video's natural ending doesn't want one.

## Enforcement points
1. **Generation time**: `generate_script.py`'s `affiliate_note` branch (lines ~140-145) already produces a no-affiliate, subscribe-or-follow closing instruction when no affiliate is selected — confirmed by direct read, this is the existing correct behavior for the "no affiliate" path, unchanged by this pass.
2. **Post-generation, pre-Quality-Gate**: `strip_affiliate_metadata_for_growth_mode(script_data)` runs on every video's generated script/metadata while `AFFILIATE_CTA_ENABLED=false`, defensively removing anything that slipped through (a URL a model included unprompted, an affiliate-shaped sentence pattern like "use my code X").
3. **Quality Gate**: check #10 (`no_forced_affiliate_mismatch`) rejects any video where `cta_type=="affiliate"` without a matched, eligible affiliate — this was already correct pre-existing behavior, documented here for completeness rather than newly built.

## Relationship to future affiliate-enabled videos
None of the above is permanent. When `AFFILIATE_CTA_ENABLED=true` is explicitly set by a human for a specific, human-approved video meeting all nine conditions in [`AFFILIATE_AND_REFERRAL_POLICY.md`](AFFILIATE_AND_REFERRAL_POLICY.md)'s eligibility list, `strip_affiliate_metadata_for_growth_mode()` is simply not called for that video — the registry, the URLs, and the disclosure text are all still there, untouched, waiting.
