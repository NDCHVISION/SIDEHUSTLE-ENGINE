"""
youtube/generate_script.py
AI script generator powered by GPT-4o (OpenAI).

Produces value-first, education-led scripts where the affiliate is
the TOOL that solves the problem — not the subject of the video.

Supports YouTube Shorts (~30s) and long-form (4-min) formats.
Generates A/B title variants, SEO description, and tags.
"""

import json
import re
import os
import random
import time
from datetime import date, datetime, timezone
from typing import Any

import openai

from locale_us import US_AUDIENCE_RULES, find_non_us_markers

MAX_RETRIES = 3
# GPT-4o and GPT-4.1 are removed from the API on 2027-01-14; gpt-6-luna is OpenAI's named
# successor. Override with SCRIPT_MODEL. If it errors or replies empty, the run falls back to
# FALLBACK_SCRIPT_MODEL, a model of a different generation with no announced shutdown
# (OpenAI deprecations page, checked 2026-12-11), so a day's upload is never lost to one model.
SCRIPT_MODEL = os.environ.get("SCRIPT_MODEL", "gpt-6-luna").strip() or "gpt-6-luna"
FALLBACK_SCRIPT_MODEL = (os.environ.get("FALLBACK_SCRIPT_MODEL", "gpt-5.6-luna").strip()
                         or "gpt-5.6-luna")
# Headroom for reasoning tokens on top of the visible JSON (empty replies fall back anyway).
REASONING_TOKEN_MULTIPLIER = 8
BACKOFF_BASE = 2


# ---------------------------------------------------------------------------
# System prompts — value-first philosophy baked in
# ---------------------------------------------------------------------------

SYSTEM_PROMPT_SHORT = """You are an expert scriptwriter for viral faceless YouTube Shorts. \
Your videos are educational and genuinely useful FIRST — the affiliate product is only mentioned \
at the very end as the tool that makes the solution easy.

The #1 rule: if someone stripped out the last 5 seconds, the video should STILL be worth watching.

STRUCTURE (about 30 seconds total):
1. HOOK (0–3 sec): One sentence, 14 words at most, that puts the viewer inside a moment \
where something of theirs is at stake: their money, their phone, their privacy, how others \
read them. Two of every three people swipe away in the first second, so the stake comes in \
the first six words, never after a setup. Openings that held people on these channels: \
"Your stolen iPhone is unlocked, and the thief knows its passcode." / "Your phone lights up \
at dinner, and everyone can read the text." / "At a hotel valet, the old-money move is \
handing over one plain card." Openings that lost them: definitions, "many people think", \
"when market rates rise", anything that sounds like the start of a lesson.
   The first sentence must be about THIS topic and instantly recognizable: a concrete \
moment, object, number, or setting the viewer has seen or lived. Never open with an \
abstract metaphor the viewer has to decode, a generic "secret they don't want you to know", \
or a money promise the video does not deliver.

2. VALUE DELIVERY (3–25 sec): Teach something genuinely useful. Use the research facts provided. \
Short punchy sentences. Sound like a smart friend, not a textbook. The viewer should feel \
they learned something real — even if they never click the link.

3. SOFT CTA (25–28 sec): One sentence naturally connecting the insight to the affiliate tool. \
"The app I use to actually do this is [name] — link in bio." NOT a sales pitch. Just a tip. \
With no affiliate tool there is no CTA at all: go straight to the loop line.

4. LOOP LINE (28–30 sec): The final sentence leads straight back into the opening line, \
so when the Short replays it sounds continuous (e.g. it ends on a setup that the first \
sentence answers). Never end on "link in bio" or "follow for more"; those go before the loop line.

STYLE:
- Write exactly as spoken aloud — conversational, direct, zero jargon.
- No em dashes or en dashes anywhere (script, titles, hook, description). Use a comma, a period or "to".
- "You" language — talk TO the viewer, not at them.
- Every sentence must make the viewer feel stupid to stop watching.
- 70–90 words total (~30 sec at 160 wpm). Shorter Shorts get watched to the end more often; cut anything that doesn't earn its second.

Return ONLY a JSON object with these exact keys (no markdown fences, no extra text):
{
  "title_a": "<hook-first SEO title, under 60 chars, no clickbait words like 'SHOCKING'>",
  "title_b": "<same topic, different angle — curiosity-driven, under 60 chars>",
  "on_screen_hook": "<see ON-SCREEN HOOK below>",
  "description": "<see DESCRIPTION below>",
  "script": "<full voiceover script as plain text — write exactly as spoken>",
  "tags": ["<tag1>", ..., "<tag10>"],
  "broll_queries": ["<shot 1>", "<shot 2>", ..., "<shot 10>"],
  "word_count": <integer>
}

ON-SCREEN HOOK: 2–5 words filling the screen for the first two seconds, while the first \
sentence is spoken. It is the only thing most people will ever read, so it must work alone, with \
the sound off, in under a second: plain words, one idea, a stake or a tension about the VIEWER \
or a person they can picture. Strong: "Thief knows your passcode", "Your savings are shrinking", \
"This fee costs you $400", "They read your texts", "Rich people skip this". Weak, never write \
these: "Balance doesn't buy votes", "Real page, unsupported claim", "Bond funds lose value", \
"Invest $100 for 20 years" (labels, riddles or lesson titles with nobody in them). Not the title, no hashtags, no emoji, no question words like "did you know", \
and never promise anything the script doesn't deliver.

DESCRIPTION: 60–120 words. Line 1 restates the hook using the main search phrase. \
Then 2–4 short sentences on what the viewer learns, naturally using 3–5 phrases people \
actually type into YouTube search about this topic (no keyword stuffing). Then the affiliate \
CTA with URL if there is one, otherwise "Follow for more". End with 3–5 relevant hashtags \
including #Shorts.

broll_queries: ten stock-footage searches, 2–4 words each, in script order, about one per sentence or clause. Each names a \
DIFFERENT concrete shot that literally shows what is being said at that point \
(e.g. "hand tapping phone screen", "luxury watch close up", "credit card bill on table"). \
The first one is the opening shot: a face, a hand or an object doing something, never a skyline \
or an empty room. Name what a camera can film, not app screens or documents. \
No abstract words like success, wealth, or technology on their own.""" + US_AUDIENCE_RULES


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
}""" + US_AUDIENCE_RULES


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
            "\nNO AFFILIATE: Never ask the viewer to follow, like or subscribe; the video shows "
            "its own subscribe button. End on the loop line. "
            "Do NOT mention any product, app, or service. "
            "The video should be 100% educational with no commercial angle.\n"
        )

    if hook_mode == "inspiration" and not hook:
        hook_line = (
            "Opening line: write a fresh hook specific to THIS topic. Name the concrete "
            "situation the viewer is in within the first sentence; no generic money or "
            "retirement opener that could sit on any video.\n"
        )
    elif hook_mode == "inspiration":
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

EDITOR_PROMPT_SHORT = """You are a tough editor for viral faceless YouTube Shorts. You receive a \
draft as JSON and return an improved version as JSON with exactly the same keys.

Check and fix, in this order:
1. First sentence: 14 words at most, about THIS topic, with the viewer's own stake in the first \
six words (a concrete moment, number, or mistake they recognize). Rewrite it if it is generic, \
abstract, off-topic, or sounds like the start of a lesson. Then read the on-screen hook alone, \
as if muted: if a stranger wouldn't know what they could lose or find out, rewrite it.
2. Every sentence earns its place. Cut filler, repetition, throat-clearing and hedging.
3. Facts: keep only claims that are accurate and stated with appropriate certainty. Remove or \
soften anything you cannot stand behind. Never invent numbers.
4. Payoff: the viewer must learn one specific, usable thing.
5. Specific, not generic: the script must contain at least one concrete specific a viewer \
could verify (a real number, a named law, product, place, brand or process step). If the \
draft has none, add one from what you can state accurately; never invent one.
6. No template filler: remove "did you know", "here's the thing", "the secret", "in today's \
world", "let's dive in", "game-changer" and similar stock phrases. Titles must not use "secret" \
unless the user message says this video's title may.
7. Loop: the last sentence must lead naturally back into the first.
8. Length: 70–90 words. Write exactly as spoken.
9. No em dashes or en dashes in any field. Use a comma, a period or "to" instead.

Keep broll_queries in script order and matching what is said; adjust them if you changed the script. \
Keep on_screen_hook to 2–5 words that match the first sentence; rewrite it if you changed that sentence. \
Keep titles under 60 characters. Replace any non-US framing (pounds, UK programs, British spelling) \
with the US equivalent. Return ONLY the JSON object.""" + US_AUDIENCE_RULES

EDITOR_REQUIRED_KEYS = ("title_a", "title_b", "description", "script", "tags", "broll_queries")
EDITOR_OPTIONAL_KEYS = ("on_screen_hook",)
EDITOR_WORD_RANGE = (55, 110)  # outside this, keep the draft rather than a broken edit


DASH_FIELDS = ("title_a", "title_b", "on_screen_hook", "description", "script")
_RANGE_DASH = re.compile(r"(?<=\d)\s*[\u2013\u2014]\s*(?=[\d$])")
_DASH = re.compile(r"\s*[\u2013\u2014]+\s*")


def strip_em_dashes(text: str) -> str:
    """Owner's rule: no em or en dashes in NDCH copy, including burned-in captions.

    "4–5%" reads as "4 to 5%"; any other dash becomes a comma.
    """
    text = _RANGE_DASH.sub(" to ", text)
    text = _DASH.sub(", ", text)
    text = re.sub(r",\s*([,.!?;:])", r"\1", text)   # "word, ." -> "word."
    text = re.sub(r"^\s*,\s*", "", text, flags=re.M)  # no line starting with a comma
    return text


def _no_dashes(result: dict[str, Any]) -> dict[str, Any]:
    for key in DASH_FIELDS:
        if isinstance(result.get(key), str):
            result[key] = strip_em_dashes(result[key])
    return result


DEFAULT_SHORT_WORDS = (70, 90)
_WRITER_LENGTH = "70–90 words total (~30 sec at 160 wpm)."
_EDITOR_LENGTH = "8. Length: 70–90 words."


def short_word_target(channel_config: dict[str, Any]) -> tuple[int, int]:
    """Per-channel Short length (channel YAML `script_words: [lo, hi]`), else 70-90."""
    raw = channel_config.get("script_words")
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        lo, hi = int(raw[0]), int(raw[1])
        if 60 <= lo < hi <= 120:   # stay inside the polish gate's 60-120 word window
            return lo, hi
    return DEFAULT_SHORT_WORDS


def with_word_target(prompt: str, lo: int, hi: int) -> str:
    """Swap the default 70-90 word target in a Short prompt for this channel's target."""
    if (lo, hi) == DEFAULT_SHORT_WORDS:
        return prompt
    secs = round(hi * 60 / 160 / 5) * 5
    prompt = prompt.replace(_WRITER_LENGTH, f"{lo}–{hi} words total (~{secs} sec at 160 wpm). "
                            f"The section timings above assume ~30 sec; stretch them to ~{secs} sec.")
    return prompt.replace(_EDITOR_LENGTH, f"8. Length: {lo}–{hi} words.")


# One mid-video open loop (Finance test). Swapped in for the single value block.
_WRITER_VALUE_START = "2. VALUE DELIVERY (3–25 sec):"
_WRITER_VALUE_END = "3. SOFT CTA (25–28 sec):"
_WRITER_OPEN_LOOP = """2. VALUE, PART ONE (3–10 sec): Pay off the hook right away with the first useful fact. \
Use the research facts provided. Short punchy sentences. Sound like a smart friend, not a textbook.

   OPEN LOOP (one sentence, at about 10–12 sec): Point at one specific thing in THIS topic that is \
still unresolved, so the viewer needs the next part. It must name something concrete from the \
script (e.g. "The fee isn't the expensive part." / "The match has a catch, and it's the timing."). \
Exactly one loop. Never a stock teaser that could sit on any video: no "wait for it", "that's not \
the craziest part", "but it gets worse", "stay until the end" or "here's where it gets interesting".

   VALUE, PART TWO (12–25 sec): Close the loop explicitly with the strongest fact or step in the \
video. It must be fully answered before the call to action. If the research has no real second \
beat, use the most useful check the viewer can run as the answer; never invent a twist or a number.

"""
_EDITOR_LOOP_ANCHOR = "7. Loop: the last sentence"
_EDITOR_OPEN_LOOP = """Mid-video open loop (check this as part of 4): roughly a third of the way in, one short \
sentence raises one specific unresolved point about THIS topic, and a later sentence answers it \
before the call to action. Keep it when you cut for length. If it is missing, vague, a stock teaser, \
exaggerated, or never answered, rewrite it from facts already in the draft.
"""


def short_script_structure(channel_config: dict[str, Any], day: date | None = None) -> str:
    """Which Short structure today's script uses: "open_loop" or "classic".

    Channel YAML `script_structure: open_loop` turns it on. With
    `script_structure_alternate: true` it runs every other day (UTC), so both
    versions share the same weeks, voice and season and can be compared.
    """
    if channel_config.get("script_structure") != "open_loop":
        return "classic"
    if channel_config.get("script_structure_alternate"):
        day = day or datetime.now(timezone.utc).date()
        return "open_loop" if day.toordinal() % 2 == 0 else "classic"
    return "open_loop"


def with_structure(prompt: str, structure: str) -> str:
    """Add the one-open-loop structure to a Short writer or editor prompt."""
    if structure != "open_loop":
        return prompt
    if _WRITER_VALUE_START in prompt:
        head, rest = prompt.split(_WRITER_VALUE_START, 1)
        _, tail = rest.split(_WRITER_VALUE_END, 1)
        return head + _WRITER_OPEN_LOOP + _WRITER_VALUE_END + tail
    return prompt.replace(_EDITOR_LOOP_ANCHOR, _EDITOR_OPEN_LOOP + _EDITOR_LOOP_ANCHOR, 1)


def _edit_short_script(client, draft: dict[str, Any], topic: str, max_tokens: int,
                       allowed_title_words: list[str] | None = None,
                       point_of_view: str = "",
                       word_target: tuple[int, int] = DEFAULT_SHORT_WORDS,
                       structure: str = "classic") -> dict[str, Any]:
    """One editor pass over a Short draft. Returns the draft unchanged on any problem."""
    try:
        payload = {k: draft.get(k) for k in EDITOR_REQUIRED_KEYS + EDITOR_OPTIONAL_KEYS}
        user = f"Topic: {topic}\n\nDraft:\n{json.dumps(payload, ensure_ascii=False)}"
        if point_of_view:
            user += ("\n\nChannel voice (keep it; don't flatten the draft into a neutral lesson):\n"
                     + point_of_view)
        if allowed_title_words:
            user += ("\n\nThis video's title MAY use: "
                     + ", ".join(f'"{w}"' for w in allowed_title_words) + ".")
        response = _create_script_completion(
            client, with_structure(with_word_target(EDITOR_PROMPT_SHORT, *word_target), structure), user, max_tokens)
        edited = json.loads(response.choices[0].message.content or "")
        if not all(edited.get(k) for k in EDITOR_REQUIRED_KEYS):
            raise ValueError("editor output missing keys")
        words = len(str(edited["script"]).split())
        lo, hi = EDITOR_WORD_RANGE
        if word_target != DEFAULT_SHORT_WORDS:
            lo, hi = word_target[0] - 15, word_target[1]
        if not lo <= words <= hi:
            raise ValueError(f"editor output is {words} words")
        merged = {**draft, **{k: edited[k] for k in EDITOR_REQUIRED_KEYS}}
        for k in EDITOR_OPTIONAL_KEYS:
            if isinstance(edited.get(k), str) and edited[k].strip():
                merged[k] = edited[k].strip()
        print(f"[generate_script] Editor pass: {len(str(draft.get('script','')).split())} -> {words} words")
        return merged
    except Exception as exc:  # noqa: BLE001
        print(f"[generate_script] Editor pass skipped ({exc}); using the draft.")
        return draft


def _create_script_completion(client, system_prompt: str, user_prompt: str, max_tokens: int):
    """Call the script model; adapt to newer models' parameters, then fall back.

    Reasoning models count their thinking toward max_completion_tokens. If they run
    out, they return an empty message (finish_reason "length") instead of an error,
    so an empty reply also falls back. That cost Finance and Tech their 2026-11-22
    uploads.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    def _fallback():
        if FALLBACK_SCRIPT_MODEL.startswith("gpt-4"):  # legacy models: old parameters
            return client.chat.completions.create(
                model=FALLBACK_SCRIPT_MODEL, messages=messages, temperature=0.85,
                max_tokens=max_tokens, response_format={"type": "json_object"},
            )
        return client.chat.completions.create(
            model=FALLBACK_SCRIPT_MODEL, messages=messages,
            max_completion_tokens=max_tokens * REASONING_TOKEN_MULTIPLIER,
            response_format={"type": "json_object"},
        )

    if SCRIPT_MODEL == FALLBACK_SCRIPT_MODEL:
        return _fallback()
    try:
        response = client.chat.completions.create(
            model=SCRIPT_MODEL, messages=messages,
            max_completion_tokens=max_tokens * REASONING_TOKEN_MULTIPLIER,
            response_format={"type": "json_object"},
        )
    except openai.RateLimitError:
        raise
    except (openai.BadRequestError, openai.NotFoundError, openai.PermissionDeniedError) as exc:
        print(f"[generate_script] {SCRIPT_MODEL} unavailable ({exc}); using {FALLBACK_SCRIPT_MODEL}.")
        return _fallback()
    choice = response.choices[0]
    if not (choice.message.content or "").strip():
        print(
            f"[generate_script] {SCRIPT_MODEL} returned no text "
            f"(finish_reason={getattr(choice, 'finish_reason', '?')}); using {FALLBACK_SCRIPT_MODEL}."
        )
        return _fallback()
    return response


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
        video_format:    "short" (~30s) or "long" (4min).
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

    word_target = short_word_target(channel_config)
    structure = short_script_structure(channel_config)
    system_prompt = (SYSTEM_PROMPT_LONG if video_format == "long"
                     else with_structure(with_word_target(SYSTEM_PROMPT_SHORT, *word_target), structure))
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
            if video_format == "short" and os.environ.get("SCRIPT_EDITOR", "on").strip().lower() != "off":
                result = _edit_short_script(
                    client, result, topic, max_tokens,
                    allowed_title_words=list(channel_config.get("_title_words_allowed_now") or []),
                    # Only channels that opt in (Luxury's voice test), so Finance and
                    # Tech stay unchanged while it runs.
                    point_of_view=(str(channel_config.get("point_of_view") or "")
                                   if channel_config.get("editor_keeps_voice") else ""),
                    word_target=word_target,
                    structure=structure,
                )
            result = _no_dashes(result)
            markers = find_non_us_markers(result)
            if markers:
                # US channels only: never ship UK/AU/CA framing; ask again.
                raise ValueError(f"script has non-US content: {', '.join(markers)}")
            result["affiliate"] = affiliate or {}
            result["video_format"] = video_format
            if video_format == "short":
                result["script_structure"] = structure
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
