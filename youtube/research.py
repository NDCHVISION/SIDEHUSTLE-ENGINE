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
- Use US figures, dollars and US rules (accounts, taxes, laws); never mix in UK, AU or CA-only products
- No generic advice — be specific"""


RESEARCH_PROMPT_LONG = """Research this topic for an 8–10 minute educational YouTube explainer: "{topic}" in the {niche} space.

Return 12–16 bullet points, grouped under these plain-text labels (no markdown headers):
FACTS: the most surprising, specific facts, each with a number, date or named source
HOW IT WORKS: the mechanism, step by step, in plain language
WORKED EXAMPLE: one realistic scenario with real numbers a viewer can follow
REAL CASES: named real-world examples, companies, products or events
MISTAKES: what people commonly get wrong, and what it costs them
WHAT TO DO: concrete, actionable steps
LATEST: anything that changed in the last 12 months (rules, prices, rates, products)

Rules:
- Every number must come from a real source; name the source in brackets, e.g. [Kelley Blue Book 2025]
- US only: US dollars, US rules, agencies and data; never UK, AU or CA figures or programs. Note when something differs by state
- No generic advice; if a fact is uncertain, say so"""

RETRY_STATUSES = {429, 500, 502, 503, 504}


RESEARCH_PROMPT_STORY = """Find true, specific material for a story-driven US video about: {topic}
Channel niche: {niche}

I need things that actually happened, not general advice or industry standards. Give me 10 to 14 bullets:
- Reported scenes: a journalist shadowing staff, a named place, what was asked for, what went wrong.
- Objects, prices, times, phone calls and mistakes a camera could film.
- One documented case where the plan failed: a leak, a lawsuit, a robbery, a hack, a public slip.
- One record or official figure with its date, and exactly what the price covers (per night, per year).
- How the system or software behind it really works, from its own documentation.
For every bullet: publication or source, date, and the plain fact. Quote nobody. Name a private person only if the
source did. Leave out anything you cannot trace to a source. No filler about standards that "vary by property"."""


def research_topic(topic: str, niche: str, depth: str = "short") -> str:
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
                "content": {"long": RESEARCH_PROMPT_LONG, "story": RESEARCH_PROMPT_STORY}.get(depth, RESEARCH_PROMPT)
                .format(topic=topic, niche=niche),
            }
        ],
        "temperature": 0.2,
        "max_tokens": 400 if depth == "short" else 1800,
    }
    timeout = REQUEST_TIMEOUT if depth == "short" else 90

    try:
        # The channel jobs start together, so Perplexity can answer 429 (rate limit);
        # it can also time out or return a 5xx. Wait and retry rather than writing
        # the script without research.
        resp = None
        for attempt in range(4):
            last = attempt == 3
            try:
                resp = requests.post(PERPLEXITY_BASE, json=payload, headers=headers, timeout=timeout)
            except (requests.Timeout, requests.ConnectionError) as exc:
                if last:
                    raise
                print(f"[research] Perplexity {type(exc).__name__}; retrying")
                time.sleep(5 * 2 ** attempt)
                continue
            if resp.status_code not in RETRY_STATUSES or last:
                break
            wait = float(resp.headers.get("Retry-After") or 0) or 5 * 2 ** attempt
            print(f"[research] Perplexity HTTP {resp.status_code}; retrying in {wait:.0f}s")
            time.sleep(min(wait, 60))
        resp.raise_for_status()
        brief = resp.json()["choices"][0]["message"]["content"].strip()
        citations = resp.json().get("citations") or resp.json().get("search_results") or []
        if depth == "long" and citations:
            urls = [c if isinstance(c, str) else c.get("url", "") for c in citations][:12]
            brief += "\n\nSOURCES:\n" + "\n".join(f"- {u}" for u in urls if u)
        print(f"[research] Brief generated ({len(brief)} chars)")
        return brief
    except Exception as exc:  # noqa: BLE001
        print(f"[research] Perplexity failed (non-fatal): {exc}")
        return ""
