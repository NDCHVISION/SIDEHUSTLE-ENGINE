"""
youtube/generate_script.py
AI script generator powered by GPT-4o (OpenAI).

Produces value-first, education-led scripts where the affiliate is
the TOOL that solves the problem — not the subject of the video.

Supports YouTube Shorts (45s) and long-form (4-min) formats.
Generates A/B title variants, SEO description, and tags.
"""

import json
import os
import random
import time
from typing import Any

import openai

MAX_RETRIES = 3
# GPT-4o is removed from the API on 2027-01-14; gpt-6-luna is OpenAI's named successor.
# Override with SCRIPT_MODEL. If the new model errors, the run falls back to gpt-4o
# (until it is retired) so a day's upload is never lost to the switch.
SCRIPT_MODEL = os.environ.get("SCRIPT_MODEL", "gpt-6-luna").strip() or "gpt-6-luna"
FALLBACK_SCRIPT_MODEL = "gpt-4o"
BACKOFF_BASE = 2


# ---------------------------------------------------------------------------
# System prompts — value-first philosophy baked in
# ---------------------------------------------------------------------------

SYSTEM_PROMPT_SHORT = """You are an expert scriptwriter for viral faceless YouTube Shorts. \
Your videos are educational and genuinely useful FIRST — the affiliate product is only mentioned \
at the very end as the tool that makes the solution easy.

The #1 rule: if someone stripped out the last 5 seconds, the video should STILL be worth watching.

STRUCTURE (45 seconds total):
1. HOOK (0–4 sec): One sentence that creates instant curiosity using a surprising fact, \
a counterintuitive claim, or a common mistake most people make. Start with the INSIGHT, \
not the product. Examples: "67% of people with savings accounts are actually losing money." \
/ "The budgeting method financial advisors won't tell you about..." \
/ "Here's why working harder is making you poorer."
   The first sentence must be about THIS topic and instantly recognizable: a concrete \
moment, object, number, or setting the viewer has seen or lived. Never open with an \
abstract metaphor the viewer has to decode, a generic "secret they don't want you to know", \
or a money promise the video does not deliver.

2. VALUE DELIVERY (4–38 sec): Teach something genuinely useful. Use the research facts provided. \
Short punchy sentences. Sound like a smart friend, not a textbook. The viewer should feel \
they learned something real — even if they never click the link.

3. SOFT CTA (38–45 sec): One sentence naturally connecting the insight to the affiliate tool. \
"The app I use to actually do this is [name] — link in bio." NOT a sales pitch. Just a tip.

STYLE:
- Write exactly as spoken aloud — conversational, direct, zero jargon.
- "You" language — talk TO the viewer, not at them.
- Every sentence must make the viewer feel stupid to stop watching.
- 100–130 words total (~45 sec at 160 wpm).

Return ONLY a JSON object with these exact keys (no markdown fences, no extra text):
{
  "title_a": "<hook-first SEO title, under 60 chars, no clickbait words like 'SHOCKING'>",
  "title_b": "<same topic, different angle — curiosity-driven, under 60 chars>",
  "description": "<2–3 sentences with the core value prop + affiliate CTA with URL + 5 relevant hashtags>",
  "script": "<full voiceover script as plain text — write exactly as spoken>",
  "tags": ["<tag1>", ..., "<tag10>"],
  "broll_queries": ["<shot 1>", "<shot 2>", "<shot 3>", "<shot 4>", "<shot 5>"],
  "word_count": <integer>
}

broll_queries: five stock-footage searches, 2–4 words each, in script order. Each names a \
DIFFERENT concrete shot that literally shows what is being said at that point \
(e.g. "hand tapping phone screen", "luxury watch close up", "credit card bill on table"). \
No abstract words like success, wealth, or technology on their own."""


SYSTEM_PROMPT_LONG = """You are an expert scriptwriter for educational faceless YouTube channels. \
Your videos deliver REAL value — viewers should learn something actionable in every video. \
The affiliate product is the solution tool mentioned naturally at the end, never the subject.

The test: could this script be a paid course lesson? If yes, it's good enough.

STRUCTURE (4 minutes):
1. HOOK (0–15 sec): A surprising fact, bold counterintuitive claim, or relatable failure story. \
Immediately communicate: "this video will change how you think about [topic]."

2. INTRO (15–30 sec): Tell them exactly what they'll learn. Make a specific promise. \
"By the end of this, you'll know the 3 things that [outcome]."

3. SECTION 1 — The Problem (30 sec–1:30): What most people get wrong and WHY. \
Use a concrete story or real example. Include the research stat here.

4. SECTION 2 — The Insight (1:30–2:30): The actual solution or framework. \
Give them the method in detail. Make it actionable enough to use TODAY.

5. SECTION 3 — The Application (2:30–3:15): Walk through a real example of the method working. \
Numbers, steps, specifics. This is where most videos go vague — DON'T.

6. OUTRO + SOFT CTA (3:15–4:00): Summarise the 3 key takeaways. Then: \
"The tool I personally use to [do the thing] is [affiliate name] — link in the description." \
Ask for the subscribe naturally.

STYLE:
- Conversational but authoritative — the knowledgeable friend who's done their research.
- Vary sentence length. Short for emphasis. Longer for explanation.
- Use rhetorical questions every 30–45 sec to re-engage.
- 580–650 words total (~4 min at 155 wpm).

Return ONLY a JSON object with these exact keys (no markdown fences):
{
  "title_a": "<keyword-first SEO title, under 70 chars>",
  "title_b": "<alternate angle on same topic, under 70 chars>",
  "description": "<3–5 sentences: what they'll learn + timestamps + affiliate CTA with URL + hashtags>",
  "script": "<full voiceover script as plain text>",
  "tags": ["<tag1>", ..., "<tag15>"],
  "word_count": <integer>
}"""


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def _build_user_prompt(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliate: dict[str, Any] | None,
    research_brief: str = "",
    video_format: str = "short",
    style_guidance: str = "",
    hook_mode: str = "verbatim",
) -> str:
    niche = channel_config.get("niche", "general")
    seo_tags = channel_config.get("seo_tags", [])
    tags_hint = ", ".join(seo_tags[:5]) if seo_tags else niche

    research_section = ""
    if research_brief:
        research_section = f"\n\nRESEARCH BRIEF (use these facts — they make the script authoritative):\n{research_brief}\n"

    format_note = ""
    if video_format == "long":
        format_note = "\n\nThis is a LONG-FORM video (4 minutes / 580–650 words). Be detailed and educational.\n"

    style_section = f"\n\nADDITIONAL STYLE GUIDANCE FOR THIS VIDEO:\n{style_guidance}\n" if style_guidance else ""

    if affiliate:
        affiliate_note = (
            f"\nAFFILIATE TOOL (mention once at the end as a natural recommendation — NOT the video's subject):\n"
            f"  Name: {affiliate.get('name', '')}\n"
            f"  What it does: {affiliate.get('description', '')}\n"
            f"  CTA line: \"{affiliate.get('cta', '')}\"\n"
            f"  URL: {affiliate.get('signup_url', '')}\n"
        )
    else:
        affiliate_note = (
            "\nNO AFFILIATE: End the video with a genuine call to action — "
            "tell the viewer to follow/subscribe for more tips like this. "
            "Do NOT mention any product, app, or service. "
            "The video should be 100% educational with no commercial angle.\n"
        )

    if hook_mode == "inspiration":
        hook_line = (
            f"Hook style reference (do NOT copy it; write a fresh opening line that is "
            f"specific to THIS topic and stronger than this example): {hook}\n"
        )
    else:
        hook_line = f"Opening hook to USE (start with this): {hook}\n"

    return (
        f"Channel niche: {niche}\n"
        f"Topic: {topic}\n"
        f"{hook_line}"
        f"SEO tags to prioritise: {tags_hint}\n"
        f"{affiliate_note}"
        f"{research_section}"
        f"{format_note}"
        f"{style_section}"
        "\nWrite the script now. Remember: teach first, sell last."
    )


# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

def _create_script_completion(client, system_prompt: str, user_prompt: str, max_tokens: int):
    """Call the script model; adapt to newer models' parameters, then fall back to gpt-4o."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if SCRIPT_MODEL == FALLBACK_SCRIPT_MODEL:
        return client.chat.completions.create(
            model=FALLBACK_SCRIPT_MODEL, messages=messages, temperature=0.85,
            max_tokens=max_tokens, response_format={"type": "json_object"},
        )
    try:
        # Newer (reasoning) models take max_completion_tokens, count reasoning toward it,
        # and may reject a custom temperature, so give headroom and omit temperature.
        return client.chat.completions.create(
            model=SCRIPT_MODEL, messages=messages,
            max_completion_tokens=max_tokens * 4,
            response_format={"type": "json_object"},
        )
    except openai.RateLimitError:
        raise
    except (openai.BadRequestError, openai.NotFoundError, openai.PermissionDeniedError) as exc:
        print(f"[generate_script] {SCRIPT_MODEL} unavailable ({exc}); using {FALLBACK_SCRIPT_MODEL}.")
        return client.chat.completions.create(
            model=FALLBACK_SCRIPT_MODEL, messages=messages, temperature=0.85,
            max_tokens=max_tokens, response_format={"type": "json_object"},
        )


def generate_script(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliates: list[dict[str, Any]],
    research_brief: str = "",
    video_format: str = "short",
    style_guidance: str = "",
    hook_mode: str = "verbatim",
) -> dict[str, Any]:
    """
    Generate a YouTube script using Claude.

    Args:
        channel_config:  Loaded channel YAML as a dict.
        hook:            Opening hook line.
        topic:           The video topic.
        affiliates:      List of affiliate dicts.
        research_brief:  Optional Perplexity research brief to ground the script in facts.
        video_format:    "short" (45s) or "long" (4min).
        style_guidance:  Optional additional style direction appended to the
                         user prompt (e.g. tone/ending/CTA guidance for a
                         specific channel's editorial pass). Empty by
                         default — every existing caller (daily_upload.yml
                         production, Tech, Luxury) is completely unaffected.
        hook_mode:       "verbatim" (default) forces the hook as the first line;
                         "inspiration" treats it as a style reference only, so
                         the model writes a fresh, topic-specific opener.

    Returns:
        dict with keys: title_a, title_b, description, script, tags, affiliate, word_count
    """
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("OPENAI_API_KEY environment variable not set.")

    client = openai.OpenAI(api_key=api_key)

    # Only use affiliates whose keywords actually match the topic
    # This prevents mismatches like an I-bonds video getting a Coinbase CTA
    def _topic_matches(aff: dict[str, Any], topic_str: str) -> bool:
        keywords = aff.get("relevant_keywords", [])
        topic_lower = topic_str.lower()
        return any(kw.lower() in topic_lower for kw in keywords)

    active = [a for a in affiliates if a.get("status") == "active"]
    matched = [a for a in active if _topic_matches(a, topic)]
    high_fit = [a for a in matched if a.get("niche_fit") == "high"]
    # If no keyword match at all - educational/no-affiliate mode
    affiliate = random.choice(high_fit) if high_fit else (random.choice(matched) if matched else None)

    system_prompt = SYSTEM_PROMPT_LONG if video_format == "long" else SYSTEM_PROMPT_SHORT
    max_tokens   = 2000 if video_format == "long" else 900

    user_prompt = _build_user_prompt(
        channel_config, hook, topic, affiliate, research_brief, video_format, style_guidance,
        hook_mode=hook_mode,
    )

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = _create_script_completion(client, system_prompt, user_prompt, max_tokens)
            raw = response.choices[0].message.content or ""
            result: dict[str, Any] = json.loads(raw)
            result["affiliate"] = affiliate or {}
            result["video_format"] = video_format
            result["word_count"] = len(result.get("script", "").split())
            return result

        except (openai.RateLimitError, openai.APIStatusError) as exc:
            last_error = exc
            wait = BACKOFF_BASE ** attempt
            print(f"[generate_script] Rate limit (attempt {attempt}). Retrying in {wait}s…")
            time.sleep(wait)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            wait = BACKOFF_BASE ** attempt
            print(f"[generate_script] Error (attempt {attempt}): {exc}. Retrying in {wait}s…")
            time.sleep(wait)

    raise RuntimeError(
        f"generate_script failed after {MAX_RETRIES} attempts. Last error: {last_error}"
    )


if __name__ == "__main__":
    import yaml

    with open("channels/finance.yaml") as f:
        cfg = yaml.safe_load(f)
    with open("affiliates/finance_affiliates.yaml") as f:
        affs = yaml.safe_load(f)["affiliates"]

    result = generate_script(
        channel_config=cfg,
        hook="Most people with a savings account are unknowingly losing money every single month.",
        topic="high yield savings accounts",
        affiliates=affs,
        research_brief="• High-yield savings accounts pay 4–5% APY vs 0.46% avg at big banks\n"
                       "• 56% of Americans have less than $1,000 saved\n"
                       "• Switching banks takes less than 10 minutes online\n"
                       "• FDIC insures up to $250k — same protection as big banks",
        video_format="short",
    )
    print(json.dumps(result, indent=2))
