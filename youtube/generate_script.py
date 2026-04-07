"""
youtube/generate_script.py
AI script generator powered by GPT-4o.

Generates a faceless YouTube Shorts script with A/B title variants,
SEO description, tags, and a natural affiliate CTA.
"""

import os
import random
import time
from typing import Any

import openai

MAX_RETRIES = 3
BACKOFF_BASE = 2  # seconds


SYSTEM_PROMPT = """You are an expert scriptwriter for viral faceless YouTube Shorts channels \
targeting audiences in the US, UK, Australia, and Canada.

Your scripts follow this EXACT structure:
1. HOOK (0–3 sec): One punchy sentence that creates instant curiosity or fear of missing out.
2. VALUE (3–38 sec): Rapid, conversational delivery of the core insight. Short sentences. \
No jargon. Sound like a smart friend talking, not a textbook.
3. CTA (38–45 sec): Naturally weave in the affiliate product as the solution, then tell \
viewers to follow/subscribe for more.

Style rules:
- Write exactly as you would speak out loud. No bullet points in the script itself.
- Use "you" language — talk directly to the viewer.
- Every sentence should make the viewer feel they'd be foolish to stop watching.
- DO NOT start sentences with "I" too many times.
- Total word count: 100–130 words (matches 45-second voiceover at ~160 wpm).

Return a JSON object with these exact keys (no markdown fences):
{
  "title_a": "<keyword-first SEO title, under 60 chars, no clickbait>",
  "title_b": "<alternate SEO title, same topic, different angle, under 60 chars>",
  "description": "<2–3 sentences expanding on the video + affiliate CTA with link + hashtags>",
  "script": "<the full voiceover script as plain text>",
  "tags": ["<tag1>", "<tag2>", ..., "<tag10>"],
  "word_count": <integer>
}"""


def _build_user_prompt(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliate: dict[str, Any],
) -> str:
    niche = channel_config.get("niche", "general")
    seo_tags = channel_config.get("seo_tags", [])
    tags_hint = ", ".join(seo_tags[:5]) if seo_tags else niche

    return (
        f"Channel niche: {niche}\n"
        f"Topic: {topic}\n"
        f"Opening hook to use: {hook}\n"
        f"Affiliate to feature: {affiliate.get('name', '')} — "
        f"CTA: \"{affiliate.get('cta', '')}\" — URL: {affiliate.get('signup_url', '')}\n"
        f"SEO tags to prioritise: {tags_hint}\n\n"
        "Write the script now."
    )


def generate_script(
    channel_config: dict[str, Any],
    hook: str,
    topic: str,
    affiliates: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Generate a full YouTube Shorts script using GPT-4o.

    Args:
        channel_config: Loaded channel YAML as a dict.
        hook: Opening hook line for the video.
        topic: The video topic.
        affiliates: List of affiliate dicts from the channel's affiliate file.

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

    user_prompt = _build_user_prompt(channel_config, hook, topic, affiliate)

    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.85,
                max_tokens=800,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or ""
            result: dict[str, Any] = json.loads(content)
            result["affiliate"] = affiliate
            # Ensure word_count is accurate
            result["word_count"] = len(result.get("script", "").split())
            return result
        except (openai.RateLimitError, openai.APIStatusError) as exc:
            last_error = exc
            wait = BACKOFF_BASE**attempt
            print(f"[generate_script] Attempt {attempt} failed ({exc}). Retrying in {wait}s…")
            time.sleep(wait)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            wait = BACKOFF_BASE**attempt
            print(f"[generate_script] Unexpected error: {exc}. Retrying in {wait}s…")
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
    )
    import json

    print(json.dumps(result, indent=2))
