"""
youtube/generate_script.py
AI script generator powered by GPT-4o.

Supports both YouTube Shorts (45s) and long-form (4-min) formats.
Generates A/B title variants, SEO description, tags, and a natural affiliate CTA.
"""

import os
import random
import time
from typing import Any

import openai

MAX_RETRIES = 3
BACKOFF_BASE = 2  # seconds


SYSTEM_PROMPT_SHORT = """You are an expert scriptwriter for viral faceless YouTube Shorts channels \
targeting audiences in the US, UK, Australia, and Canada.

Your scripts follow this EXACT structure:
1. HOOK (0-3 sec): One punchy sentence that creates instant curiosity or fear of missing out.
2. VALUE (3-38 sec): Rapid, conversational delivery of the core insight. Short sentences. \
No jargon. Sound like a smart friend talking, not a textbook.
3. CTA (38-45 sec): Naturally weave in the affiliate product as the solution, then tell \
viewers to follow/subscribe for more.

Style rules:
- Write exactly as you would speak out loud. No bullet points in the script itself.
- Use "you" language -- talk directly to the viewer.
- Every sentence should make the viewer feel they'd be foolish to stop watching.
- DO NOT start sentences with "I" too many times.
- Total word count: 100-130 words (matches 45-second voiceover at ~160 wpm).

Return a JSON object with these exact keys (no markdown fences):
{
  "title_a": "<keyword-first SEO title, under 60 chars, no clickbait>",
  "title_b": "<alternate SEO title, same topic, different angle, under 60 chars>",
  "description": "<2-3 sentences expanding on the video + affiliate CTA with link + hashtags>",
  "script": "<the full voiceover script as plain text>",
  "tags": ["<tag1>", "<tag2>", ..., "<tag10>"],
  "word_count": <integer>
}"""


SYSTEM_PROMPT_LONG = """You are an expert scriptwriter for faceless YouTube channels \
targeting audiences in the US, UK, Australia, and Canada.

You create engaging 4-minute educational/informational videos with high watch-time retention.

Your scripts follow this EXACT structure:
1. HOOK (0-15 sec): A compelling opening that immediately grabs attention. Start with a \
surprising fact, bold claim, or relatable problem.
2. INTRO (15-30 sec): Brief overview of what the viewer will learn. Set expectations.
3. SECTION 1 (30 sec - 1:30): First major point with a concrete example or story.
4. SECTION 2 (1:30 - 2:30): Second major point building on the first. Include data or proof.
5. SECTION 3 (2:30 - 3:15): Third point or practical application. Make it actionable.
6. CTA + OUTRO (3:15 - 4:00): Summarize key takeaways, weave in the affiliate product \
naturally as the solution, and ask viewers to subscribe.

Style rules:
- Write exactly as you would speak out loud. Conversational but authoritative.
- Use "you" language -- talk directly to the viewer.
- Include transition phrases between sections to maintain flow.
- Vary sentence length to keep rhythm interesting.
- Use rhetorical questions to re-engage the viewer every 30-45 seconds.
- DO NOT start sentences with "I" too many times.
- Total word count: 580-650 words (matches 4-minute voiceover at ~155 wpm).

Return a JSON object with these exact keys (no markdown fences):
{
  "title_a": "<keyword-first SEO title, under 70 chars, no clickbait>",
  "title_b": "<alternate SEO title, same topic, different angle, under 70 chars>",
  "description": "<3-5 sentences expanding on the video + timestamps + affiliate CTA with link + hashtags>",
  "script": "<the full voiceover script as plain text>",
  "tags": ["<tag1>", "<tag2>", ..., "<tag15>"],
  "word_count": <integer>
}"""


def _build_user_prompt(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliate: dict[str, Any],
    video_format: str = "short",
) -> str:
    niche = channel_config.get("niche", "general")
    seo_tags = channel_config.get("seo_tags", [])
    tags_hint = ", ".join(seo_tags[:5]) if seo_tags else niche

    format_instruction = ""
    if video_format == "long":
        format_instruction = (
            "\nThis is a LONG-FORM video (4 minutes). Write a detailed, "
            "educational script with 580-650 words. Include concrete examples, "
            "data points, and actionable advice. Make it worth watching all "
            "the way through.\n"
        )

    return (
        f"Channel niche: {niche}\n"
        f"Topic: {topic}\n"
        f"Opening hook to use: {hook}\n"
        f"Affiliate to feature: {affiliate.get('name', '')} -- "
        f"CTA: \"{affiliate.get('cta', '')}\" -- URL: {affiliate.get('signup_url', '')}\n"
        f"SEO tags to prioritise: {tags_hint}\n"
        f"{format_instruction}\n"
        "Write the script now."
    )


def generate_script(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliates: list[dict[str, Any]],
    video_format: str = "short",
) -> dict[str, Any]:
    """
    Generate a YouTube script using GPT-4o.

    Args:
        channel_config: Loaded channel YAML as a dict.
        hook: Opening hook line for the video.
        topic: The video topic.
        affiliates: List of affiliate dicts from the channel's affiliate file.
        video_format: "short" for Shorts (45s) or "long" for long-form (4min).

    Returns:
        dict with keys: title_a, title_b, description, script, tags, affiliate, word_count
    """
    import json  # local import for clarity

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("OPENAI_API_KEY environment variable not set.")

    client = openai.OpenAI(api_key=api_key)

    # Pick a high-fit affiliate, fall back to any
    high_fit = [a for a in affiliates if a.get("niche_fit") == "high"]
    affiliate = random.choice(high_fit) if high_fit else random.choice(affiliates)

    # Select prompt and max_tokens based on format
    if video_format == "long":
        system_prompt = SYSTEM_PROMPT_LONG
        max_tokens = 2000
    else:
        system_prompt = SYSTEM_PROMPT_SHORT
        max_tokens = 800

    user_prompt = _build_user_prompt(channel_config, hook, topic, affiliate, video_format)

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.85,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or ""
            result: dict[str, Any] = json.loads(content)
            result["affiliate"] = affiliate
            result["video_format"] = video_format
            # Ensure word_count is accurate
            result["word_count"] = len(result.get("script", "").split())
            return result
        except (openai.RateLimitError, openai.APIStatusError) as exc:
            last_error = exc
            wait = BACKOFF_BASE**attempt
            print(f"[generate_script] Attempt {attempt} failed ({exc}). Retrying in {wait}s...")
            time.sleep(wait)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            wait = BACKOFF_BASE**attempt
            print(f"[generate_script] Unexpected error: {exc}. Retrying in {wait}s...")
            time.sleep(wait)

    raise RuntimeError(
        f"generate_script failed after {MAX_RETRIES} attempts. Last error: {last_error}"
    )


if __name__ == "__main__":
    import yaml

    channel_path = "channels/finance.yaml"
    affiliates_path = "affiliates/finance_affiliates.yaml"

    with open(channel_path) as f:
        cfg = yaml.safe_load(f)
    with open(affiliates_path) as f:
        affs = yaml.safe_load(f)["affiliates"]

    result = generate_script(
        channel_config=cfg,
        hook="The one money habit that separates the rich from everyone else...",
        topic="passive income ideas with no money",
        affiliates=affs,
        video_format="long",
    )
    import json
    print(json.dumps(result, indent=2))
