"""
youtube/research.py
Perplexity AI research step — generates a factual brief before script writing.

Gives the script generator real stats, surprising angles, and common mistakes
so the final script feels authoritative rather than generic.

Gracefully returns empty string if PERPLEXITY_API_KEY is not set.
"""

import os
import time
import requests

PERPLEXITY_BASE = "https://api.perplexity.ai/v1/sonar"  # chat/completions ended Sep 27, 2026
REQUEST_TIMEOUT = 30

# Research prompt tuned per niche — extracts the most scroll-stopping facts
RESEARCH_PROMPT = """Research this topic for a short educational video script: "{topic}" in the {niche} space.

Return EXACTLY 4 bullet points — no headers, no preamble:
• The most surprising or counterintuitive fact about this topic (with a specific number if possible)
• The most common mistake people make related to this topic
• One actionable tip that most people in this niche don't know
• A specific stat, study, or real-world example that backs up why this matters

Rules:
- Each bullet must be under 25 words
- Focus on facts that would make someone STOP scrolling
- Prioritise US/UK/AU/CA relevance
- No generic advice — be specific"""


def research_topic(topic: str, niche: str) -> str:
    """
    Use Perplexity to research a topic and return a factual brief.

    Args:
        topic: The video topic (e.g. "emergency fund mistakes").
        niche: Channel niche — "finance", "tech", or "luxury".

    Returns:
        A string of bullet points, or "" if PERPLEXITY_API_KEY is not set or call fails.
    """
    api_key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
    if not api_key:
        print("[research] PERPLEXITY_API_KEY not set — skipping research step.")
        return ""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "sonar",
        "messages": [
            {
                "role": "user",
                "content": RESEARCH_PROMPT.format(topic=topic, niche=niche),
            }
        ],
        "temperature": 0.2,
        "max_tokens": 400,
    }

    try:
        # The three channel jobs start together, so Perplexity can answer 429
        # (rate limit); wait and retry rather than writing without research.
        for attempt in range(4):
            resp = requests.post(
                PERPLEXITY_BASE, json=payload, headers=headers, timeout=REQUEST_TIMEOUT
            )
            if resp.status_code != 429 or attempt == 3:
                break
            wait = float(resp.headers.get("Retry-After") or 0) or 5 * 2 ** attempt
            print(f"[research] Perplexity rate-limited; retrying in {wait:.0f}s")
            time.sleep(min(wait, 60))
        resp.raise_for_status()
        brief = resp.json()["choices"][0]["message"]["content"].strip()
        print(f"[research] Brief generated ({len(brief)} chars)")
        return brief
    except Exception as exc:  # noqa: BLE001
        print(f"[research] Perplexity failed (non-fatal): {exc}")
        return ""
