"""
youtube/longform.py
8–10 minute widescreen explainers: the watch-hours side of the funnel.

Shorts don't count toward YouTube's watch-hour threshold; public long-form
videos do, and they earn far more per view. This module makes one long video
for a channel, built from the same parts as the Shorts engine but shaped for
long-form retention:

  * script: no channel intro, value in the first 30 seconds, an open loop that
    pays off near the end, 5–7 sections with a mini-payoff each, real specifics
  * one render per section (its own footage + voice), ~4.5 s shots, joined, then
    one music bed under the whole video
  * chapters (timestamps) written into the description automatically
  * three high-contrast thumbnails with the channel logo (variant A is set on
    the video; all three are saved for YouTube Studio's Test & Compare)
  * narration measured after voicing; if it's under ~8:20, the thinnest body
    sections are deepened with one more researched specific and re-voiced, and
    a video under 8:00 (YouTube's mid-roll line) is never uploaded
  * uploaded PRIVATE: a person reviews it before it goes public

Usage:
    python youtube/longform.py --channel finance [--topic "..."]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import yaml

sys.path.insert(0, str(Path(__file__).parent))

import clip_rules  # noqa: E402
import screens  # noqa: E402
from locale_us import US_AUDIENCE_RULES  # noqa: E402

ROOT = Path(__file__).parent.parent
CHANNELS_DIR = Path(__file__).parent / "channels"
TOPICS_FILE = Path(__file__).parent / "longform_topics.yaml"
HANDMADE_DIR = Path(__file__).parent / "handmade_longform"   # scripts written in ChatGPT, one JSON per video
LOG_FILE = ROOT / "longform_log.jsonl"
WORK_DIR = ROOT / "temp" / "longform"

TARGET_WORDS = (1400, 1600)          # 8:00+ is needed for mid-roll ads; voice runs ~150-165 wpm
ACCEPT_WORDS = (1330, 1800)          # outside this, regenerate
MIN_SECONDS = 480                    # YouTube's mid-roll line; a shorter video never uploads
TARGET_SECONDS = 500                 # narration aim after voicing (margin for rounding and the music tail)
MAX_EXPAND_ROUNDS = 2                # deepen-and-revoice passes before giving up
MAX_ADD_WORDS_PER_SECTION = 140      # one worked example or case, not padding
SHOT_SECONDS_LONG = 4.5              # visual change every few seconds, not frantic
CLIPS_PER_SECTION = 14               # most; six clips came round three times in a 75 s section
MIN_CLIPS_PER_SECTION = 6
MUSIC_VOLUME_LONG = 0.07
THUMB_SIZE = (1280, 720)

# Per-channel thumbnail palette: (panel colour, accent text colour)
THUMB_PALETTE = {
    "finance": ((11, 31, 58), (255, 212, 0)),     # deep navy + electric yellow
    "luxury": ((10, 10, 10), (232, 194, 107)),    # black + gold
    "tech": ((8, 12, 20), (0, 229, 255)),         # near-black + cyan
}

SYSTEM_PROMPT_LONGFORM = """You write 8–10 minute faceless YouTube explainers that people \
watch to the end. Educational first; every section must teach something specific.

LENGTH: 1,400–1,600 words of narration in total. The video MUST run past 8 minutes, so never go under 1,400 words.

STRUCTURE:
1. Opening section (about 30 seconds, 70–90 words). No greeting, no channel intro, no \
"in this video". Open with the most surprising concrete specific about the topic, put in \
terms the viewer can picture: two things side by side, or a stake in their own money, \
address or belongings ("Two people owe exactly $10,000"). Not a statistic about an agency, \
a state or an industry. Within the first 15 seconds, \
speak what the first cover text says (its number, question or claim) and give the viewer a \
concrete fact that begins to answer it. Make one promise in one short sentence. Never list \
what the video will cover. Plant one open loop: a specific unanswered question that a later \
section resolves.
2. Six or seven body sections, 180–260 words each. Each opens with a mini-hook (a \
question or tension), delivers one clear mini-payoff (a fact, a worked example with real \
numbers, or a named real-world example), and ends with one sentence that pulls into the \
next section. Pay off the open loop in the last body section. One body section unpacks \
the single biggest number in the video in plain words: what it really means and what it \
doesn't. The last body section gives the viewer a new action, consequence \
or insight that follows from what came before. Never walk through steps already given.
3. Closing section (60–90 words): the three takeaways in one line each, then one call \
to action to subscribe for the next deep-dive. No "link in bio".

RULES:
- Write exactly as spoken: conversational, direct, "you" language, varied sentence length.
- Use the research facts provided. Never invent statistics, quotes or studies; if a number \
is an illustration, say so ("say you earn $60,000").
- Say it once. Each tip, step, warning and payoff belongs to one section. A different \
example, number or case does not make the same point new. Cut repeated points and replace \
them with genuinely new information. Never tease a payoff already delivered. Only the \
closing recap may repeat takeaways.
- No stock filler: no "did you know", "here's the thing", "the secret", "game-changer", \
"let's dive in", "without further ado", "smash that like button".
- Follow the channel point of view.
- Tone: direct, a little dark, built to move the viewer to act. No em dashes. Never use \
the words "noise" or "the work". Never promise how often videos come out.

Return ONLY a JSON object with these keys:
{
  "title_a": "<searchable, keyword-first title under 70 characters, phrased as a plain question or head-to-head the viewer can picture, e.g. 'Luxury Handbags vs. Cars: Which Holds Value?'; no clickbait words like SECRET or SHOCKING>",
  "title_b": "<a different angle on the same topic, under 70 characters>",
  "description": "<150–250 words. First two lines summarise the video using the main search phrase. Then what they'll learn, using 4–6 phrases people actually search. Then one short closing line, dark and motivational, ending with 💪. End with 7 hashtags on one line, the channel's own tag first (#NDCHFinance, #NDCHTech or #NDCHLuxury). Do NOT write timestamps; they are added automatically.>",
  "tags": ["<15 search tags>"],
  "sections": [
    {"title": "<chapter title, under 40 characters>", "text": "<narration for this section>", "broll": ["<10 different concrete stock-footage searches, 2–4 words each, in the order they're mentioned; things a camera can film, never app screens or abstractions. Each search names what is really there in that sentence: the person, object or place. No visual puns or stand-ins (no moving boxes for 'transfer', no fence for 'locked out', no calculator for a document). Keep the time of day and the era right: night stays night, and a modern place gets modern phones and clothes>"], "graphics": [{"at": "<4–8 words copied exactly from this section's text, where the graphic appears>", "title": "<under 30 characters>", "rows": ["<up to 5 short rows, or [label, value] pairs, in the order they are said>"], "kind": "<path for menu steps, list for anything else>"}]}
  ],
  "thumbnail_texts": ["<3 options, 2–4 words each, each a different angle, not a copy of the title. The first asks the video's question in 2–3 words, the way 'BAG OR CAR?' does, so the cover and title_a tell the same story. Each must carry a concrete stake: a dollar figure, percentage or number from the script (e.g. '$27,500 GONE'), or a sharp contrast ('$0 DOWN = TRAP'). Never vague phrases like 'where the value goes'.>"],
  "thumbnail_query": "<a stock PHOTO search showing a person with a clear, honest emotion tied to the topic, e.g. 'worried man looking at car invoice'>"
}

GRAPHICS: use on-screen graphics for settings, documents, bills, listings, lists and named \
amounts the viewer needs to compare. Plan 3 to 6 in the whole video, at most 2 per section. \
If more than 6 are needed, combine related material. If fewer than 3 are justified, use \
fewer. Return an empty list for sections that need none. Rows use only words and numbers \
spoken in that section.""" + US_AUDIENCE_RULES


# ---------------------------------------------------------------------------
# Config, topics, log
# ---------------------------------------------------------------------------

def load_channel_config(channel: str) -> dict[str, Any]:
    cfg = yaml.safe_load((CHANNELS_DIR / f"{channel}.yaml").read_text(encoding="utf-8")) or {}
    env_voice = os.environ.get(f"ELEVENLABS_VOICE_ID_{channel.upper()}", "").strip()
    if env_voice:
        cfg["voice_id"] = env_voice
    return cfg


def read_log(path: Path = LOG_FILE) -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


# Keep reviewed aliases narrow: the keys are normalized opening questions, not
# broad keywords. These descriptions referred to the same episodes under
# different wording in the original YAML and the saved-script catalog.
_ALIASES = {
    "debt avalanche vs snowball": "debt avalanche vs debt snowball",
    "high yield savings vs money market funds": "high yield savings vs money market account vs money market fund",
    "what michelin inspectors actually look for from the first bite to the bill": "michelin inspectors",
    "why the ultra wealthy avoid logos": "quiet luxury",
    "the tipping and service habits of the very wealthy and what they reveal": "the tipping habits of the wealthy",
}
REFILL_AT = 8


def _topic_keys(*labels: str | None) -> set[str]:
    """Compare full labels and stable premises, ignoring punctuation and case."""
    keys = set()
    for text in labels:
        if not text:
            continue
        # Keep the initial question when the research notes after it change.
        lead = re.split(r"[:?]\s+", text.strip(), maxsplit=1)[0]
        for phrase in (text, lead):
            key = " ".join(re.findall(r"[a-z0-9]+", phrase.casefold().replace("’", "").replace("'", "")))
            if key:
                keys.add(_ALIASES.get(key, key))
    return keys


def _seen(channel: str, log: list[dict[str, Any]]) -> set[str]:
    seen = set()
    for row in log:
        if row.get("channel") == channel:
            seen.update(_topic_keys(row.get("topic"), row.get("title"), row.get("title_a"), row.get("title_b")))
    return seen


def _selection_log() -> list[dict[str, Any]]:
    # This is an established catalog. Treat missing history as an error, not a
    # blank slate. A caller can still pass log=[] for a new catalog in tests.
    log = read_log(LOG_FILE)
    if not log:
        raise RuntimeError(f"No long-form history in {LOG_FILE.name}; verify the catalog before generating.")
    return log


def available_topics(channel: str, topics_file: Path, log: list[dict[str, Any]]) -> list[str]:
    topics = (yaml.safe_load(topics_file.read_text(encoding="utf-8")) or {}).get(channel) or []
    if not isinstance(topics, list):
        raise ValueError(f"Expected a list for {channel} in {topics_file.name}")
    seen = _seen(channel, log)
    unused = []
    for topic in topics:
        if not isinstance(topic, str) or not (keys := _topic_keys(topic)):
            raise ValueError(f"Invalid {channel} brief in {topics_file.name}: {topic!r}")
        if seen.isdisjoint(keys):
            unused.append(topic.strip())
            seen.update(keys)
    return unused


def next_topic(channel: str, topics_file: Path = TOPICS_FILE, log: list[dict[str, Any]] | None = None) -> str:
    """First unused research brief; warn well before the list runs out."""
    unused = available_topics(channel, topics_file, _selection_log() if log is None else log)
    if not unused:
        raise RuntimeError(f"No unused long-form topics left for {channel}; add more to {topics_file.name}.")
    remaining = len(unused) - 1
    if remaining <= REFILL_AT:
        print(f"::warning::Only {remaining} {channel} briefs left after this pick. "
              f"Review fresh topics for {topics_file.name}; do not reset the log.")
    return unused[0]


# ---------------------------------------------------------------------------
# Script
# ---------------------------------------------------------------------------

def script_words(data: dict[str, Any]) -> int:
    return sum(len(str(s.get("text", "")).split()) for s in data.get("sections") or [])


def validate_script(data: dict[str, Any]) -> list[str]:
    """Problems that make a script unusable (empty list = OK)."""
    problems = []
    sections = data.get("sections") or []
    if len(sections) < 5:
        problems.append(f"only {len(sections)} sections")
    for i, s in enumerate(sections):
        if not str(s.get("text", "")).strip():
            problems.append(f"section {i + 1} has no text")
        if not s.get("title"):
            problems.append(f"section {i + 1} has no title")
    words = script_words(data)
    if not ACCEPT_WORDS[0] <= words <= ACCEPT_WORDS[1]:
        problems.append(f"{words} words (want {TARGET_WORDS[0]}–{TARGET_WORDS[1]})")
    for key in ("title_a", "description"):
        if not data.get(key):
            problems.append(f"missing {key}")
    if len(data.get("thumbnail_texts") or []) < 1:
        problems.append("no thumbnail_texts")
    return problems


# Story shape for channels with `longform_style: story` in their config. Sent after the
# base instructions, for the writer and the editor, so other channels are unchanged.
STORY_RULES = """
STORY SHAPE (this channel: where it conflicts with the explainer structure or title \
instructions, this wins. Length, fact, copy and JSON rules still apply in full):
- ONE SCENE. The video follows one situation from start to finish (one arrival, one \
dinner, one conversation). Every section moves it forward in time or raises what is at risk.
- WANT AND OBSTACLE. The opening shows a person who wants something specific and what \
stands in the way.
- SUSPENSE, NOT SURPRISE. In the opening, tell the viewer something the people in the \
scene don't know yet, then make them wait for it. That is the open loop.
- "BUT" AND "THEREFORE". Each section exists because of the one before it: it changed \
something, or it got in the way. If two sections could swap places, rewrite them. Never \
move on with "another thing", "next" or "also".
- PLANT AND PAY OFF. One small object or detail from the opening returns in the last body \
section and means something different by then.
- SHOW THE OBJECT. Show the planted object within the first 15 seconds and again within the \
final 15 seconds. Both broll searches name the same object with the same identifying \
details ("white luggage tag closeup").
- LEAVE SPACE. Show what someone does and let the viewer draw the conclusion. Reveal the \
rule, never lecture.
- ONE TURN. The last body section holds the single moment where the viewer sees the \
situation differently. It replaces the "practical test". The closing gives that one idea \
in a line or two instead of three takeaways, then the subscribe line.
- HONEST SCENES. A scene that is not a documented event must be set up as an illustration \
("picture a guest", "say a couple walks in"). Never invent a named person, a quote or a \
staff member's story, and never narrate as if you were there.
- SAY IT ONCE. Tell the viewer the guest or scene is invented in one short sentence in the \
opening, then never again. Do not write "in this fictional example", "available sources", \
"published standards", "not a universal rule" or anything else that sounds like a disclaimer. \
If a fact is too weak to state plainly, leave it out and use a stronger one.
- REAL MATERIAL. Build the scene out of documented things that happened: a named place, a \
year, a price, an object, a phone call, a mistake. At least six across the video, each \
dropped into the scene where it belongs, never listed. Say where it comes from in a few \
words only when it helps ("a reporter spent a day there"). Name a private person only if \
the brief gives the publication and the date.
- SOMETHING GOES WRONG. By the middle, a specific person or event threatens what the guest \
wants. The ending answers it with something real, not with advice or a checklist.
- HONEST PRICES. A price on the cover or in the first line must be the real unit price. \
Three nights at $8,000 is never "a $24,000 room".
- TITLE. title_a names the scene or the unspoken rule in plain words, under 70 characters. \
It does not need to be a question or a head-to-head.
"""


_HEDGE_RX = re.compile(
    r"fictional|illustrat(?:ion|ive)|available sources|published (?:standards?|interviews?|hotel)|universal"
    r"|not (?:a|an) (?:u\.?s\.? )?(?:rule|proof|standard)|(?:do|does) not establish|vary by property|not a documented",
    re.IGNORECASE)
MAX_HEDGES = 2


def story_problems(data: dict[str, Any]) -> list[str]:
    """A story that keeps stopping to cover itself (Dec 25, 2026: 20 disclaimers in nine minutes)."""
    script = " ".join(str(s.get("text", "")) for s in data.get("sections") or [])
    found = _HEDGE_RX.findall(script)
    if len(found) > MAX_HEDGES:
        return [f"{len(found)} disclaimers ({', '.join(sorted({f.lower() for f in found})[:4])}); say it once, in the opening"]
    return []


_COMMON = set(("a an the and to of in on for with is are was be it its this that your you they them their his her "
               "she he we i as at by or not do does if so but from can will may one before after then than when what how "
               "who which into out up only just no have has had more most any all each every same still also about over "
               "there here my our us me").split())
TEACHES_GRAPHICS = '"graphics"' in SYSTEM_PROMPT_LONGFORM      # only ask for graphics once the writer is told the format
MENU_PATH = re.compile(r"\bSettings\b[^.?!]{0,80}(?:,|then|tap|choose|select|open)\s+[A-Z]")
SAME_POINT, REPEATS = 0.5, 3      # half of a sentence's own words; three such sentences between two sections


def _points(text: str) -> list[set[str]]:
    out = []
    for s in re.split(r"(?<=[.!?])\s+", text):
        plain = s.lower().replace("’", "").replace("'", "")
        words = {re.sub(r"(ing|ed|es|s)$", "", w) for w in re.findall(r"[a-z0-9]+", plain) if w not in _COMMON and len(w) > 2}
        if len(s.split()) >= 7 and len(words) >= 5:
            out.append(words)
    return out


def craft_problems(data: dict[str, Any]) -> list[str]:
    """What cost the Dec 29 long videos points in review: a section that re-teaches another, and a
    cover number the opening never says. Sent back to the writer, but never the reason a video is lost."""
    sections = data.get("sections") or []
    out = []
    body = [_points(str(s.get("text", ""))) for s in sections[1:-1]]
    for i, first in enumerate(body):
        for j in range(i + 1, len(body)):
            same = sum(1 for a in first for b in body[j] if len(a & b) / min(len(a), len(b)) >= SAME_POINT)
            if same >= REPEATS:
                out.append(f"'{sections[j + 1].get('title')}' repeats '{sections[i + 1].get('title')}'; say it once")
    if sections and (cover := str((data.get("thumbnail_texts") or [""])[0])):
        opening = str(sections[0].get("text", ""))
        missing = [n for n in re.findall(r"\d[\d,]*(?:\.\d+)?", cover) if n not in opening]
        if missing:
            out.append(f"the cover says {', '.join(missing)} but the opening never does")
    for s in sections:
        text = str(s.get("text", ""))
        out += [f"{s.get('title')}: {p}" for p in screens.problems(s)]
        if TEACHES_GRAPHICS and MENU_PATH.search(text) and not screens.usable(s):
            out.append(f"'{s.get('title')}' walks through settings with no graphic showing the path")
        wrong = [q for q in s.get("broll") or [] if isinstance(q, str) and clip_rules.mismatch(q, text)]
        if wrong:
            out.append(f"'{s.get('title')}' asks for footage that isn't what is said: {', '.join(wrong)}")
    return out


def style_rules(cfg: dict[str, Any]) -> str:
    """Extra script instructions for this channel ("" = the standard explainer)."""
    return STORY_RULES if cfg.get("longform_style") == "story" else ""


def write_script(channel: str, cfg: dict[str, Any], topic: str, research: str) -> dict[str, Any]:
    import openai
    import generate_script as gs

    client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
    recent = [e.get("title") for e in read_log() if e.get("channel") == channel and e.get("title")]
    user = (
        f"Channel niche: {cfg.get('niche', channel)}\n"
        f"CHANNEL POINT OF VIEW: {cfg.get('point_of_view', '')}\n"
        f"Topic: {topic}\n"
        + (f"\nRESEARCH BRIEF (use these facts):\n{research}\n" if research else "")
        + ("\nLong videos already published on this channel (don't repeat their angles):\n"
           + "\n".join(f"- {t}" for t in recent[-15:]) + "\n" if recent else "")
        + style_rules(cfg)
        + f"\nToday's date: {datetime.now(timezone.utc):%B %Y}. Write the script now."
    )
    last: list[str] = []
    for attempt in range(1, 4):
        resp = gs._create_script_completion(client, SYSTEM_PROMPT_LONGFORM, user, 6000)
        try:
            data = json.loads(resp.choices[0].message.content or "")
        except ValueError as exc:
            last = [f"bad JSON: {exc}"]
            continue
        last = validate_script(data) + (story_problems(data) if style_rules(cfg) else [])
        craft = craft_problems(data)
        if craft and attempt < 3:                      # worth another draft, not worth losing the video
            last += craft
        elif craft:
            print(f"[longform] Script notes: {'; '.join(craft)}")
        if not last:
            print(f"[longform] Script: {len(data['sections'])} sections, {script_words(data)} words")
            return data
        print(f"[longform] Script attempt {attempt} rejected: {'; '.join(last)}")
        user += f"\n\nYour previous draft was rejected: {'; '.join(last)}. Fix that."
    raise RuntimeError(f"Long-form script failed after 3 attempts: {'; '.join(last)}")


# ---------------------------------------------------------------------------
# Revision: the "modify" step of research -> write -> revise
# ---------------------------------------------------------------------------
#
# The owner's flow is Perplexity research, a ChatGPT draft, then a ChatGPT
# revision. Shorts already get an editor pass; long-forms written through the
# API went straight from draft to voice. This pass is a second model call
# acting as editor, fact-checker and retention editor. It never makes things
# worse: if its output breaks any check below, the draft is used unchanged.

REVISE_PROMPT_LONGFORM = """You are the senior editor on an 8 to 10 minute faceless YouTube \
explainer. You are three people at once: a fact-checker, a retention editor who has studied \
why viewers leave long videos, and the keeper of the channel's voice. You receive the draft \
as JSON plus the research brief it was written from. Return the improved script as JSON \
with exactly the same keys and the SAME NUMBER of sections, plus two new keys described below.

Work in this order:

1. FACT AUDIT. List every specific claim: each number, percentage, dollar amount, date, \
named law or rule, named company, product or study. Check each against the research brief.
   - Supported by the brief: keep it, worded no more strongly than the brief.
   - A worked example or hypothetical: keep it only if the narration labels it as one \
("say you earn $60,000"). Add the label if it is missing.
   - Not in the brief and not something you are highly confident is accurate as of \
today's date: remove it or rewrite the sentence without the specific. Never invent a \
replacement number, source, quote or study.
   If there is no brief, keep only claims you are highly confident are accurate as of \
today's date and soften or cut the rest.

2. THE FIRST 15 SECONDS (about 40 words). This decides whether anyone stays. The first \
sentence must put a concrete stake in front of the viewer that they can picture: their \
money, their phone, their home, two things side by side. No greeting, no channel name, no \
"in this video", no slow setup. By the end of the opening section the viewer must know \
what they will be able to do by the end, and there must be one specific open loop.

3. THE OPEN LOOP. Confirm the loop planted in the opening is paid off, explicitly, in the \
last body section. If it isn't, fix the payoff or change the loop so it is.

4. RETENTION RHYTHM. Long videos lose people in flat stretches. In every body section:
   - open with tension: a question, a contradiction, or a common mistake;
   - deliver one payoff with real numbers, a worked example, or a named real case;
   - end with one sentence that pulls into the next section.
   Alternate intensity: a hard number or reveal, then a breather that explains it plainly, \
then the next reveal. About once a minute, give the viewer a reason to keep watching: a \
reversal, a "most people get this wrong" moment, or a callback to the open loop.

5. CUT. Remove filler, hedging, repetition, throat-clearing and anything said twice. If two \
sections teach the same step, keep the better one and give the other \
genuinely new information, not another example of the same point. \
Banned: "did you know", "here's the thing", "the secret", "game-changer", "let's dive in", \
"without further ado", "in today's world", "smash that like button", "link in bio", and \
the words "noise" and "the work". Never promise how often videos come out.

6. VOICE. Keep the channel point of view. Direct, a little dark, built to move the viewer \
to act. Spoken English, "you" language, varied sentence length. No em dashes or en dashes \
anywhere: use a comma, a period or "to".

7. KEEP THE SHAPE. Total narration 1,400 to 1,600 words. If you cut, replace it with a \
sharper specific from the brief, never with padding. Chapter titles under 40 characters. \
Each section's broll list stays 10 different concrete stock-footage searches in the order things are \
said; update them where you changed the text. Replace any search that is a visual pun or a \
stand-in, or that has the wrong time of day or era. Keep each section's graphics, with "at" \
copied exactly from the final text and only words and numbers that section says.

8. PACKAGING. title_a under 70 characters, keyword-first, telling the same story as the \
opening. thumbnail_texts: 3 options of 2 to 4 words, each carrying a concrete stake from \
the final script (a number, a dollar figure or a sharp contrast). The description keeps \
its required shape and hashtags and must not claim anything the script no longer says.

Add these two keys:
  "edit_notes": ["<up to 6 short notes on the most important changes you made>"],
  "fact_audit": [{"claim": "<short claim>", "status": "supported" | "illustration" | "removed"}]

Return ONLY the JSON object.""" + US_AUDIENCE_RULES

REVISE_KEYS = ("title_a", "title_b", "description", "tags", "sections",
               "thumbnail_texts", "thumbnail_query")
BANNED_PHRASES = ("did you know", "here's the thing", "the secret", "game-changer", "game changer",
                  "let's dive in", "without further ado", "in today's world", "smash that like",
                  "link in bio", "noise", "the work")
_BANNED_RX = re.compile("|".join(r"\b" + re.escape(p) + r"\b" for p in BANNED_PHRASES), re.IGNORECASE)
_DASH_RX = re.compile(r"[–—]")


def style_problems(data: dict[str, Any]) -> list[str]:
    """Owner's copy rules, checked in code (dashes, banned words, non-US framing)."""
    from locale_us import find_non_us_markers

    text_fields = [str(data.get(k) or "") for k in ("title_a", "title_b", "description")]
    text_fields += [str(s.get("text", "")) + " " + str(s.get("title", "")) for s in data.get("sections") or []]
    text_fields += [str(t) for t in data.get("thumbnail_texts") or []]
    blob = "\n".join(text_fields)
    problems = []
    if _DASH_RX.search(blob):
        problems.append("em/en dash")
    banned = sorted({m.group(0).lower() for m in _BANNED_RX.finditer(blob)})
    if banned:
        problems.append("banned wording: " + ", ".join(banned))
    flat = {"title_a": data.get("title_a"), "title_b": data.get("title_b"),
            "description": data.get("description"), "tags": data.get("tags"),
            "script": " ".join(str(s.get("text", "")) for s in data.get("sections") or [])}
    markers = find_non_us_markers(flat)
    if markers:
        problems.append("non-US: " + ", ".join(markers))
    return problems


def revise_script(client, draft: dict[str, Any], topic: str, research: str,
                  point_of_view: str = "", extra_rules: str = "", fix: list[str] | None = None) -> dict[str, Any]:
    """Editor, fact-check and retention pass over an API-written draft.

    Returns the revised script, or the draft unchanged if the revision is
    missing anything, changes the section count, breaks a length check, or
    breaks one of the owner's copy rules the draft itself passed.
    """
    import generate_script as gs

    try:
        payload = {k: draft.get(k) for k in REVISE_KEYS}
        user = (
            f"Topic: {topic}\n"
            + (f"CHANNEL POINT OF VIEW (keep it):\n{point_of_view}\n" if point_of_view else "")
            + (f"\nRESEARCH BRIEF:\n{research}\n" if research else "\nRESEARCH BRIEF: none was available.\n")
            + extra_rules
            + (f"\nFIX THESE FIRST: {'; '.join(fix)}.\n" if fix else "")
            + f"\nToday's date: {datetime.now(timezone.utc):%B %Y}.\n"
            + f"\nDraft:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        resp = gs._create_script_completion(client, REVISE_PROMPT_LONGFORM, user, 9000)
        edited = json.loads(resp.choices[0].message.content or "")
        if not isinstance(edited, dict) or not all(edited.get(k) for k in ("title_a", "description", "sections")):
            raise ValueError("revision is missing keys")
        if len(edited["sections"]) != len(draft.get("sections") or []):
            raise ValueError(f"revision changed the section count "
                             f"({len(draft.get('sections') or [])} -> {len(edited['sections'])})")
        for s, old in zip(edited["sections"], draft["sections"]):
            s.setdefault("graphics", old.get("graphics") or [])      # re-checked against the final words later
            s["text"] = gs.strip_em_dashes(str(s.get("text", "")))
            s["title"] = gs.strip_em_dashes(str(s.get("title", "")))
        for k in ("title_a", "title_b", "description"):
            if isinstance(edited.get(k), str):
                edited[k] = gs.strip_em_dashes(edited[k])
        merged = {**draft, **{k: edited[k] for k in REVISE_KEYS if edited.get(k)}}
        problems = validate_script(merged) + (story_problems(merged) if extra_rules else [])
        if problems:
            raise ValueError("; ".join(problems))
        new_style = [p for p in style_problems(merged) if p not in style_problems(draft)]
        if new_style:
            raise ValueError("; ".join(new_style))
        audit = [a for a in edited.get("fact_audit") or [] if isinstance(a, dict)]
        removed = sum(1 for a in audit if a.get("status") == "removed")
        merged["revision"] = {
            "applied": True,
            "notes": [str(n) for n in (edited.get("edit_notes") or [])][:6],
            "fact_audit": audit,
        }
        print(f"[longform] Revision pass: {script_words(draft)} -> {script_words(merged)} words, "
              f"{len(audit)} claims audited, {removed} removed")
        return merged
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Revision pass skipped ({exc}); using the draft.")
        return {**draft, "revision": {"applied": False, "reason": str(exc)[:300]}}


def repair(client, data: dict[str, Any], topic: str, research: str, cfg: dict[str, Any], tries: int = 2) -> dict[str, Any]:
    """Send what craft_problems still finds back to the editor. A new version is kept only if it has fewer."""
    for _ in range(tries):
        left = craft_problems(data)
        if not left:
            break
        print(f"[longform] Repairing: {'; '.join(left)}")
        new = revise_script(client, data, topic, research, str(cfg.get("point_of_view", "")), style_rules(cfg), fix=left)
        if len(craft_problems(new)) >= len(left):
            continue
        data = {**new, "revision": data.get("revision") or new.get("revision")}
    return data


def load_handmade_script(path: str | Path, channel: str) -> dict[str, Any]:
    """A long-form script drafted in ChatGPT, edited and fact-checked, then saved as JSON.

    The file has the same keys the script model returns, plus "channel" and
    "topic". It must pass the same checks as a generated script, and it must
    already be long enough: the deepen-and-revoice step needs the API, so it
    is skipped for these. Raises ValueError so a broken hand-off fails loudly.
    """
    from locale_us import find_non_us_markers

    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = ROOT / p
    data = json.loads(p.read_text(encoding="utf-8"))
    if str(data.get("channel", "")).strip().lower() != channel:
        raise ValueError(f"{p.name} is for channel {data.get('channel')!r}, not {channel!r}")
    if not str(data.get("topic", "")).strip():
        raise ValueError(f"{p.name} has no topic")
    problems = validate_script(data)
    if problems:
        raise ValueError(f"{p.name}: {'; '.join(problems)}")
    flat = {"title_a": data.get("title_a"), "title_b": data.get("title_b"), "description": data.get("description"),
            "script": " ".join(str(s.get("text", "")) for s in data["sections"]), "tags": data.get("tags")}
    markers = find_non_us_markers(flat)
    if markers:
        raise ValueError(f"{p.name} has non-US content: {', '.join(markers)}")
    return data


# ---------------------------------------------------------------------------
# Length: reach 8:00 by deepening sections, never by padding
# ---------------------------------------------------------------------------
#
# Word counts don't fix length: each channel's voice reads at its own pace
# (Finance ~163 wpm, Tech ~153), so the Nov 22 Finance (1,218 words, 7:29) and
# Luxury (1,221 words, 7:37) videos came in under 8:00. The narration is now
# measured after voicing. If it's short, the thinnest body sections get one
# more concrete specific from the research (a worked example, a named case, a
# common mistake), only those sections are re-voiced, and a final check stops
# any video under 8:00 from uploading.

EXPAND_PROMPT = """You deepen one section of a long-form YouTube explainer script. \
The video is a little short, and the fix must make it better, not longer for its own sake.

Add about {add} words to this section by adding ONE of these, whichever the research supports best:
- a worked example with real numbers, step by step,
- a named real-world case with what happened and why it matters,
- a common mistake people make here and exactly how to avoid it.

RULES:
- Keep the section's opening mini-hook and its last sentence (the pull into the next section) as they are.
- Use only facts from the research brief or the section itself. Never invent statistics, quotes or studies; \
label illustrations ("say you earn $60,000").
- Don't repeat anything the other sections already cover (their titles are listed).
- No filler, no restating, no "let's", "here's the thing", "did you know".
- Written exactly as spoken, same voice as the rest.

Return ONLY a JSON object: {{"text": "<the full new section narration>", \
"broll": ["<10 different concrete stock-footage searches, 2-4 words each, in the order mentioned>"]}}""" + US_AUDIENCE_RULES


def narration_wps(words: int, seconds: float) -> float:
    """Measured words per second of this channel's voice (falls back to 160 wpm)."""
    return words / seconds if words > 0 and seconds > 0 else 160 / 60


def plan_expansion(
    sections: list[dict[str, Any]], seconds: list[float], target: float = TARGET_SECONDS,
) -> list[tuple[int, int]]:
    """[(section index, words to add)] to bring the narration up to target.

    Only body sections (not the opening or closing) are deepened, the thinnest
    first, at most MAX_ADD_WORDS_PER_SECTION each. Empty list = long enough.
    """
    total = sum(seconds)
    if total >= target or len(sections) < 3:
        return []
    words = [len(str(s.get("text", "")).split()) for s in sections]
    wps = narration_wps(sum(words), total)
    need = int((target - total) * wps * 1.1) + 1
    body = sorted(range(1, len(sections) - 1), key=lambda i: words[i])
    plan = []
    for i in body:
        if need <= 0:
            break
        add = min(MAX_ADD_WORDS_PER_SECTION, max(need, 40))
        plan.append((i, add))
        need -= add
    return plan


def expand_section(
    client, data: dict[str, Any], index: int, add: int, research: str,
) -> dict[str, Any] | None:
    """The section with one more concrete specific, or None if the model's draft isn't usable."""
    import generate_script as gs

    sec = data["sections"][index]
    others = [s.get("title", "") for j, s in enumerate(data["sections"]) if j != index]
    user = (
        f"SECTION TITLE: {sec.get('title', '')}\nSECTION TEXT:\n{sec.get('text', '')}\n\n"
        "OTHER SECTIONS (don't repeat them):\n" + "\n".join(f"- {t}" for t in others)
        + (f"\n\nRESEARCH BRIEF:\n{research}" if research else "")
    )
    old_words = len(str(sec.get("text", "")).split())
    try:
        resp = gs._create_script_completion(client, EXPAND_PROMPT.format(add=add), user, 2500)
        new = json.loads(resp.choices[0].message.content or "")
        text = str(new.get("text", "")).strip()
        grew = len(text.split()) - old_words
        if grew < add * 0.6 or grew > add * 1.8:
            raise ValueError(f"grew by {grew} words, asked for {add}")
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Couldn't deepen section {index + 1} ({exc}).")
        return None
    broll = [q for q in new.get("broll") or [] if isinstance(q, str)] or sec.get("broll") or []
    print(f"[longform] Deepened section {index + 1} '{sec.get('title')}': +{grew} words")
    return {**sec, "text": text, "broll": broll[:CLIPS_PER_SECTION]}


def length_problem(total_seconds: float) -> str | None:
    """Why a finished video must not upload (None = long enough)."""
    if total_seconds < MIN_SECONDS:
        return (f"runs {format_timestamp(total_seconds)}, under the "
                f"{format_timestamp(MIN_SECONDS)} needed for mid-roll ads")
    return None


# ---------------------------------------------------------------------------
# Media helpers
# ---------------------------------------------------------------------------

def probe_duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True, text=True,
    ).stdout.strip()
    return float(out or 0)


def format_timestamp(seconds: float) -> str:
    s = int(round(seconds))
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def build_chapters(titles: list[str], durations: list[float]) -> str:
    """YouTube chapter block: first at 0:00, one line per section."""
    lines, t = [], 0.0
    for title, dur in zip(titles, durations):
        lines.append(f"{format_timestamp(t)} {title}")
        t += dur
    return "Chapters:\n" + "\n".join(lines)


def concat_videos(paths: list[str], out: str) -> str:
    listing = Path(out).with_suffix(".txt")
    listing.write_text("".join(f"file '{Path(p).resolve()}'\n" for p in paths))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c", "copy", "-movflags", "+faststart", out], check=True)
    return out


def mix_music(video: str, music: str | None, out: str) -> str:
    """Always writes `out`: its name is the keyword file name the upload needs."""
    if not music or not Path(music).exists():
        return shutil.copyfile(video, out)
    try:
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-i", video, "-stream_loop", "-1", "-i", music,
            "-filter_complex",
            f"[1:a]volume={MUSIC_VOLUME_LONG}[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", out,
        ], check=True)
        return out
    except subprocess.CalledProcessError as exc:
        print(f"[longform] Music mix failed ({exc}); keeping narration only")
        return shutil.copyfile(video, out)


def pick_music(channel: str, work: Path) -> str | None:
    try:
        from media_quality import generate_music_bed
        path = generate_music_bed(channel, str(work / "music.mp3"))
        if path:
            return path
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Music bed failed ({exc})")
    from generate_video import MUSIC_DIR
    files = sorted(MUSIC_DIR.glob("*.mp3")) + sorted(MUSIC_DIR.glob("*.wav"))
    return str(files[0]) if files else None


# ---------------------------------------------------------------------------
# Thumbnails
# ---------------------------------------------------------------------------

def _font(size: int):
    from PIL import ImageFont
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                 "C:/Windows/Fonts/arialbd.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    from generate_video import _bundled_font  # never Pillow's tiny bitmap default
    return _bundled_font(size)


def _fit_text(draw, text: str, box_w: int, box_h: int, max_size: int = 210, min_size: int = 56):
    """Largest font + whole-word wrap (max 3 lines) that fits the box."""
    for size in range(max_size, min_size - 1, -4):
        font = _font(size)
        for width in range(len(text), 3, -1):
            lines = textwrap.wrap(text, width=width, break_long_words=False)
            if len(lines) > 3:
                break
            w = max(draw.textlength(line, font=font) for line in lines)
            h = len(lines) * int(size * 1.08)
            if w <= box_w and h <= box_h:
                return font, lines, size
    font = _font(min_size)
    return font, textwrap.wrap(text, width=14, break_long_words=False)[:3], min_size


def _cover(img, size):
    from PIL import Image
    w, h = img.size
    scale = max(size[0] / w, size[1] / h)
    img = img.resize((int(w * scale) + 1, int(h * scale) + 1), Image.LANCZOS)
    left, top = (img.width - size[0]) // 2, (img.height - size[1]) // 3
    return img.crop((left, top, left + size[0], top + size[1]))


def render_thumbnail(photo_path: str | None, text: str, variant: str, channel: str,
                     out_path: str, logo_path: str | None = None) -> str:
    """
    1280x720 high-contrast thumbnail. Variants (for Test & Compare):
      A: photo + dark gradient on the left + accent-colour text
      B: solid brand panel on the left, photo on the right, white text
      C: darkened full photo, centred white text, last word in the accent colour
    Logo sits top-right (YouTube's duration badge covers bottom-right).
    """
    from PIL import Image, ImageDraw, ImageFilter

    panel, accent = THUMB_PALETTE.get(channel, ((15, 15, 15), (255, 212, 0)))
    W, H = THUMB_SIZE
    base = Image.new("RGB", (W, H), panel)
    photo = None
    if photo_path and Path(photo_path).exists():
        try:
            photo = Image.open(photo_path).convert("RGB")
        except OSError:
            photo = None
    text = text.upper().strip()
    draw = ImageDraw.Draw(base)

    if variant == "B":
        if photo:
            base.paste(_cover(photo, (int(W * 0.58), H)), (int(W * 0.42), 0))
        draw = ImageDraw.Draw(base)
        draw.rectangle([0, 0, int(W * 0.45), H], fill=panel)
        font, lines, size = _fit_text(draw, text, int(W * 0.39), int(H * 0.80))
        y = (H - len(lines) * int(size * 1.08)) // 2
        for line in lines:
            draw.text((48, y), line, font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
            y += int(size * 1.08)
    elif variant == "C":
        if photo:
            base = _cover(photo, (W, H))
            base = Image.blend(base, Image.new("RGB", (W, H), (0, 0, 0)), 0.45)
        draw = ImageDraw.Draw(base)
        font, lines, size = _fit_text(draw, text, int(W * 0.90), int(H * 0.70))
        y = (H - len(lines) * int(size * 1.08)) // 2
        for i, line in enumerate(lines):
            x = (W - draw.textlength(line, font=font)) // 2
            colour = accent if i == len(lines) - 1 else (255, 255, 255)
            draw.text((x, y), line, font=font, fill=colour, stroke_width=6, stroke_fill=(0, 0, 0))
            y += int(size * 1.08)
    else:  # "A"
        if photo:
            base = _cover(photo, (W, H))
        grad = Image.new("L", (W, 1))
        for x in range(W):
            grad.putpixel((x, 0), int(235 * max(0.0, 1 - x / (W * 0.7))))
        shade = Image.new("RGB", (W, H), (0, 0, 0))
        base = Image.composite(shade, base, grad.resize((W, H)))
        draw = ImageDraw.Draw(base)
        font, lines, size = _fit_text(draw, text, int(W * 0.60), int(H * 0.80))
        y = (H - len(lines) * int(size * 1.08)) // 2
        for line in lines:
            draw.text((52, y), line, font=font, fill=accent, stroke_width=7, stroke_fill=(0, 0, 0))
            y += int(size * 1.08)

    if logo_path and Path(logo_path).exists():
        try:
            d = 116
            logo = _cover(Image.open(logo_path).convert("RGB"), (d, d))
            mask = Image.new("L", (d, d), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, d - 1, d - 1], fill=255)
            ring = Image.new("RGB", (d + 8, d + 8), (255, 255, 255))
            ring_mask = Image.new("L", (d + 8, d + 8), 0)
            ImageDraw.Draw(ring_mask).ellipse([0, 0, d + 7, d + 7], fill=255)
            base.paste(ring, (W - d - 36, 28), ring_mask)
            base.paste(logo, (W - d - 32, 32), mask)
        except OSError:
            pass

    base = base.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=3))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    base.save(out_path, "JPEG", quality=90, optimize=True)  # YouTube limit: 2 MB
    return out_path


def make_cover(photo: str | None, text: str, variant: str, channel: str, data: dict[str, Any],
               out_path: str, logo: str | None = None) -> str:
    """The designed NDCH cover (covers.py); the plain layout above if that can't be drawn."""
    try:
        from covers import render_cover
        return render_cover(photo, text, variant, channel, hero_for(channel, "", data, 0), out_path)
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Designed cover {variant} failed ({exc}); using the plain one")
        return render_thumbnail(photo, text, variant, channel, out_path, logo)


def fetch_thumbnail_photo(query: str, out_path: str) -> str | None:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key or not query:
        return None
    try:
        r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key},
                         params={"query": query, "orientation": "landscape", "size": "large", "per_page": 5},
                         timeout=30)
        r.raise_for_status()
        photos = r.json().get("photos") or []
        if not photos:
            return None
        img = requests.get(photos[0]["src"].get("large2x") or photos[0]["src"]["original"], timeout=60)
        img.raise_for_status()
        Path(out_path).write_bytes(img.content)
        return out_path
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Thumbnail photo search failed ({exc})")
        return None


def frame_from_video(video: str, at: float, out_path: str) -> str | None:
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", video,
                        "-frames:v", "1", "-q:v", "2", out_path], check=True)
        return out_path
    except subprocess.CalledProcessError:
        return None


def _youtube(channel: str):
    import google.oauth2.credentials
    from googleapiclient.discovery import build
    from upload_youtube import _get_credentials
    c = _get_credentials(channel)
    creds = google.oauth2.credentials.Credentials(
        token=None, refresh_token=c.refresh_token, token_uri=c.token_uri,
        client_id=c.client_id, client_secret=c.client_secret,
        scopes=["https://www.googleapis.com/auth/youtube"],
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def fetch_channel_logo(channel: str, out_path: str) -> str | None:
    """The channel's own avatar (its logo), via the API."""
    try:
        items = _youtube(channel).channels().list(part="snippet", mine=True).execute().get("items") or []
        thumbs = items[0]["snippet"]["thumbnails"]
        url = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default"))["url"]
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        Path(out_path).write_bytes(r.content)
        return out_path
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Could not fetch channel logo ({exc})")
        return None


def set_thumbnail(channel: str, video_id: str, path: str) -> bool:
    try:
        from googleapiclient.http import MediaFileUpload
        _youtube(channel).thumbnails().set(videoId=video_id, media_body=MediaFileUpload(path, mimetype="image/jpeg")).execute()
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[longform] Could not set thumbnail ({exc}); custom thumbnails need a phone-verified channel")
        return False


COVERS_DIR = ROOT / "longform_covers"


def save_covers(video_id: str, thumbs: list[str]) -> list[str]:
    """Copy the cover options into the repo (committed by the workflow) so they can
    be placed on the video later, e.g. once the channel is phone-verified."""
    import shutil
    COVERS_DIR.mkdir(exist_ok=True)
    saved = []
    for t in thumbs:
        dest = COVERS_DIR / f"{video_id}__{Path(t).name}"
        shutil.copyfile(t, dest)
        saved.append(str(dest.relative_to(ROOT)))
    return saved


def place_pending_covers(log_path: Path = LOG_FILE) -> int:
    """Try again to set cover A on every long video whose cover didn't take.
    Rewrites the log with thumbnail_set updated. Returns how many were placed."""
    entries = read_log(log_path)
    placed = 0
    for e in entries:
        if e.get("thumbnail_set") or not e.get("covers") or not e.get("video_id"):
            continue
        cover = ROOT / e["covers"][0]
        if cover.exists() and set_thumbnail(e["channel"], e["video_id"], str(cover)):
            e["thumbnail_set"] = True
            placed += 1
            print(f"[longform] Cover placed on {e['video_id']} ({e.get('title')})")
    if placed:
        log_path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in entries), encoding="utf-8")
    return placed


def channel_for_weekday(weekday: int) -> str | None:
    """Weekly long-form schedule (Central time): Mon Finance, Wed Tech, Fri Luxury."""
    return {0: "finance", 2: "tech", 4: "luxury"}.get(weekday)


def longform_on_hold(channel: str) -> bool:
    """True when the channel config sets `longform_on_hold: true` (owner decision,
    e.g. the long-form trigger in docs/CADENCE_AND_TREND_RULES.md). Only the weekly
    scheduled run skips; a manual run for a named channel still works."""
    try:
        cfg = yaml.safe_load((CHANNELS_DIR / f"{channel}.yaml").read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return False
    return bool(cfg.get("longform_on_hold"))


def notify(message: str) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if url:
        try:
            requests.post(url, json={"content": message}, timeout=15)
        except requests.RequestException:
            pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _saved_queue(channel: str, log: list[dict[str, Any]]):
    """Saved scripts still take priority. Skip renamed copies as well as used filenames."""
    done = {Path(str(e["script_file"])).name for e in log
            if e.get("channel") == channel and e.get("script_file")}
    seen = _seen(channel, log)
    for path in sorted((HANDMADE_DIR / channel).glob("*.json")):
        if path.name in done:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        keys = _topic_keys(data.get("topic"), data.get("title_a"), data.get("title_b"))
        if seen.isdisjoint(keys):
            seen.update(keys)
            yield path


def next_handmade_script(channel: str, log: list[dict[str, Any]] | None = None) -> Path | None:
    queue = _saved_queue(channel, _selection_log() if log is None else log)
    return next(queue, None)


def show_topic_queue(channel: str) -> bool:
    """Read-only preflight. No credentials, research, generation or uploads."""
    log = _selection_log()
    ready = True
    for name in ([channel] if channel else ["finance", "tech", "luxury"]):
        saved = list(_saved_queue(name, log))
        topics = available_topics(name, TOPICS_FILE, log + [load_handmade_script(path, name) for path in saved])
        count = len(saved) + len(topics)
        next_up = saved[0].name if saved else (topics[0] if topics else "EMPTY")
        print(f"{name}: {count} unused (saved: {len(saved)}, briefs: {len(topics)})"
              f"{' (REFILL)' if count <= REFILL_AT else ''}\n  Next: {next_up}")
        ready = ready and count > 0
    return ready


def _choose_input(channel: str, topic: str | None, script_file: str | None,
                  log: list[dict[str, Any]]) -> tuple[str, str | None, dict[str, Any] | None]:
    if not script_file and not topic:
        auto = next_handmade_script(channel, log)
        if auto:
            script_file = str(auto.relative_to(ROOT)) if auto.is_relative_to(ROOT) else str(auto)
            print(f"[longform] No script file given; using the next ChatGPT script: {script_file}")
    if script_file and any(row.get("channel") == channel and row.get("script_file")
                           and Path(row["script_file"]).name == Path(script_file).name for row in log):
        raise RuntimeError(f"Already uploaded this saved script on {channel}: {script_file}")
    handmade = load_handmade_script(script_file, channel) if script_file else None
    selected = handmade["topic"] if handmade else (topic or next_topic(channel, TOPICS_FILE, log))
    titles = handmade or {}
    keys = _topic_keys(selected, titles.get("title_a"), titles.get("title_b"))
    if not keys or not _seen(channel, log).isdisjoint(keys):
        raise RuntimeError(f"Empty or repeated long-form topic/title on {channel}: {selected}")
    return selected, script_file, handmade


def one_voice(voices: list[str], sections: list[dict[str, Any]], voice_id: str, channel: str) -> list[str]:
    """If ElevenLabs gave out partway, redo its sections so one voice carries the whole video."""
    from generate_voice import generate_voice, voice_provider

    if len({voice_provider(v) for v in voices}) < 2:
        return voices
    print("[longform] ElevenLabs stopped partway; redoing its sections in the free voice")
    return [generate_voice(sec["text"], voice_id, str(Path(v).with_name(Path(v).stem + "_free.mp3")), channel)
            if voice_provider(v) == "elevenlabs" else v
            for v, sec in zip(voices, sections)]


def without_replaced(log: list[dict[str, Any]], video_id: str, channel: str) -> list[dict[str, Any]]:
    """The log without a rejected video, so its saved script can be made again."""
    rows = {r.get("video_id"): r for r in log if r.get("channel") == channel}
    if video_id not in rows:
        raise RuntimeError(f"--replaces {video_id}: no such {channel} long-form in the log")
    gone: set[str] = set()
    while video_id in rows and video_id not in gone:  # and anything that one had replaced
        gone.add(video_id)
        video_id = rows[video_id].get("replaces") or ""
    return [r for r in log if not (r.get("channel") == channel and r.get("video_id") in gone)]


def hero_for(channel: str, section_title: str, data: dict[str, Any], i: int, used: list | None = None) -> str | None:
    """The 3D object on a section's title card: its own subject, or the video's on the first card."""
    import heroes
    chosen = data.get("section_objects") or []             # a saved script can name its own
    want = data.get("cover_object") if i == 0 else (chosen[i] if i < len(chosen) else None)
    if want in heroes.available():
        return want
    if i == 0:
        # Not the object on the channel's last two covers: they sit side by side on the page.
        rows = [r for r in read_log() if r.get("channel") == channel and r.get("cover_object")]
        recent = [r["cover_object"] for r in rows if r.get("title") != data.get("title_a")][-2:]
        return heroes.pick(channel, str(data.get("title_a", "")), str(data.get("title_b", "")), " ".join(data.get("tags") or [])[:200],
                           avoid=recent)
    return heroes.pick(channel, section_title, str(data["sections"][i].get("text", ""))[:400], avoid=used or [])


def clips_needed(seconds: float) -> int:
    """Enough clips that a section rarely shows one twice."""
    return max(MIN_CLIPS_PER_SECTION, min(CLIPS_PER_SECTION, math.ceil(seconds / SHOT_SECONDS_LONG)))


def review_parts(video: str, folder: Path, seconds: int = 105) -> list[str]:
    """The finished video as small clips (under 3.8 MB each), so Gemini can watch and hear it before release."""
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", "scale=640:-2,fps=15", "-c:v", "libx264",
                    "-preset", "veryfast", "-b:v", "190k", "-maxrate", "220k", "-bufsize", "440k", "-pix_fmt", "yuv420p",
                    "-force_key_frames", f"expr:gte(t,n_forced*{seconds})", "-c:a", "aac", "-ac", "1", "-b:a", "48k",
                    "-f", "segment", "-segment_time", str(seconds), "-reset_timestamps", "1",
                    str(folder / "part_%d.mp4")], check=True)
    return sorted(str(p) for p in folder.glob("part_*.mp4"))


def footage_sheet(videos: list[str], durations: list[float], out: str) -> str | None:
    """One picture with a frame about every 5 s of every section, for a look before release."""
    from PIL import Image

    frames = []
    for i, (video, length) in enumerate(zip(videos, durations)):
        count = max(3, round(length / 5))
        for n in range(count):
            shot = frame_from_video(video, length * (n + 0.5) / count, f"{out}.{i}_{n}.jpg")
            if shot:
                with Image.open(shot) as im:
                    frames.append(im.convert("RGB").resize((320, 180)))
                Path(shot).unlink(missing_ok=True)
    if not frames:
        return None
    sheet = Image.new("RGB", (320 * 6, 180 * -(-len(frames) // 6)))
    for n, im in enumerate(frames):
        sheet.paste(im, (320 * (n % 6), 180 * (n // 6)))
    sheet.save(out, quality=82)
    return out


def make_long_video(channel: str, topic: str | None = None, script_file: str | None = None,
                    replaces: str | None = None) -> dict[str, Any]:
    log = _selection_log()
    if replaces:
        log = without_replaced(log, replaces, channel)
    topic, script_file, handmade = _choose_input(channel, topic, script_file, log)

    from fetch_footage import fetch_footage
    from generate_video import generate_video
    from generate_voice import fallback_reason, generate_voice, voice_provider
    from research import research_topic
    from upload_youtube import token_channel, upload_video, keyword_filename

    cfg = load_channel_config(channel)
    expected = str(cfg.get("channel_name", "")).strip()
    bound = token_channel(channel)
    if bound and expected and bound[1].strip().lower() != expected.lower():
        raise RuntimeError(f"YOUTUBE_REFRESH_TOKEN_{channel.upper()} posts to '{bound[1]}', not '{expected}'.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work = WORK_DIR / f"{channel}_{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    print(f"[longform] {expected or channel}: {topic}")

    if handmade:
        research = ""
        data = {k: v for k, v in handmade.items() if k not in ("channel", "topic", "source")}
        print(f"[longform] ChatGPT script: {len(data['sections'])} sections, {script_words(data)} words")
        for note in craft_problems(data):
            print(f"::warning::[longform] {note}")
    else:
        research = research_topic(topic, cfg.get("niche", channel),
                                  depth="story" if style_rules(cfg) else "long") or ""
        if not research:
            notify(f"**[{channel.upper()}] Long video: Perplexity research failed**, script written without it ({topic})")
        data = write_script(channel, cfg, topic, research)
        import openai
        data = revise_script(openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "")), data, topic,
                             research, str(cfg.get("point_of_view", "")), style_rules(cfg))
        data = repair(openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY", "")), data, topic, research, cfg)
    if not _seen(channel, log).isdisjoint(_topic_keys(data.get("title_a"), data.get("title_b"))):
        raise RuntimeError(f"Repeated long-form title on {channel}; stopping before narration.")
    (work / "script.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))

    voice_id = cfg.get("voice_id", "")

    # Voice every section first, then measure: the voice's own pace decides the length.
    voices = [generate_voice(sec["text"], voice_id, str(work / f"s{i:02d}_voice.mp3"), channel)
              for i, sec in enumerate(data["sections"])]
    voices = one_voice(voices, data["sections"], voice_id, channel)
    seconds = [probe_duration(v) for v in voices]
    print(f"[longform] Narration: {format_timestamp(sum(seconds))}")
    client = None
    for rnd in range(1, (0 if handmade else MAX_EXPAND_ROUNDS) + 1):  # deepening needs the API
        plan = plan_expansion(data["sections"], seconds)
        if not plan:
            break
        if client is None:
            import openai
            client = openai.OpenAI(api_key=os.environ.get("OPENAI_API_KEY", ""))
        print(f"[longform] Narration short of {format_timestamp(TARGET_SECONDS)}; deepening "
              f"{len(plan)} section(s) (round {rnd})")
        changed = False
        for i, add in plan:
            new = expand_section(client, data, i, add, research)
            if new is None:
                continue
            data["sections"][i] = new
            voices[i] = generate_voice(new["text"], voice_id, str(work / f"s{i:02d}_voice_r{rnd}.mp3"), channel)
            seconds[i] = probe_duration(voices[i])
            changed = True
        if not changed:
            break
        voices = one_voice(voices, data["sections"], voice_id, channel)
        seconds = [probe_duration(v) for v in voices]
        print(f"[longform] Narration now {format_timestamp(sum(seconds))}")
    (work / "script.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    if sum(seconds) < MIN_SECONDS:
        why = length_problem(sum(seconds))
        notify(f"**[{channel.upper()}] Long video NOT made**: narration {why}, even after deepening ({topic})")
        raise RuntimeError(f"Long-form narration too short: {why}")

    # A saved script can name clips turned down by eye ("footage_skip_ids": ["pexels:123"]).
    used_ids: set[str] = {str(i).lower() for i in (handmade or {}).get("footage_skip_ids") or []}
    footage_log: list[dict[str, Any]] = []
    section_videos, durations, titles = [], [], []
    section_heroes: list = []                              # a different object on every card
    for i, sec in enumerate(data["sections"]):
        section_heroes.append(hero_for(channel, sec["title"], data, i, [h for h in section_heroes if h]))
    subscribe_in = min(3, len(data["sections"]) - 1)      # once, after the video has given something
    for i, sec in enumerate(data["sections"]):
        print(f"[longform] Section {i + 1}/{len(data['sections'])}: {sec['title']}")
        voice = voices[i]
        records: list[dict[str, Any]] = []
        want = clips_needed(seconds[i])
        queries = clip_rules.searches([q for q in sec.get("broll") or [] if isinstance(q, str)], sec["text"])[:CLIPS_PER_SECTION]
        belongs = clip_rules.clip_check(sec["text"])
        clips = fetch_footage(
            keywords=[], count=want, orientation="landscape",
            # A chapter title ("What 2,400 Photos Proves") is a poor search; only use it with nothing better.
            topic="" if queries else sec["title"], priority_queries=queries,
            exclude_ids=used_ids, records_out=records, accept=belongs,
        )
        used_ids |= {r.get("id", "") for r in records}
        footage_log += [{"section": i + 1, **{k: r.get(k) for k in ("id", "page_url", "query")}} for r in records]
        if not clips:
            clips = fetch_footage(keywords=topic.split()[:4], count=want, orientation="landscape",
                                  topic=topic, exclude_ids=used_ids, accept=belongs)
        video = generate_video(
            footage_paths=clips, voice_path=voice, script=sec["text"], channel_config=cfg,
            output_path=str(work / f"s{i:02d}.mp4"), video_format="long", hook_text="",
            shot_seconds=SHOT_SECONDS_LONG, use_music=False, encode_preset="veryfast",
            channel=channel, chapter=sec["title"] if i else str((data.get("thumbnail_texts") or [sec["title"]])[0]),
            chapter_no=i, hero=section_heroes[i], subscribe=i == subscribe_in, seed=i, graphics=screens.usable(sec),
        )
        section_videos.append(video)
        durations.append(probe_duration(video))
        titles.append(sec["title"])

    (work / "footage.json").write_text(json.dumps(footage_log, indent=1))
    try:
        footage_sheet(section_videos, durations, str(work / "footage_sheet.jpg"))
    except Exception as exc:  # noqa: BLE001  (a review aid must never stop the video)
        print(f"[longform] No footage sheet ({exc})")
    joined = concat_videos(section_videos, str(work / "joined.mp4"))
    final_name = keyword_filename(data["title_a"], fallback=f"{channel}_{stamp}")
    final = mix_music(joined, pick_music(channel, work), str(work / final_name))
    try:  # loudness to -14 LUFS / -1 dBTP, then stop on a broken file
        from final_qa import finish as final_check
        final, qa, qa_warnings = final_check(final, "long")
    except RuntimeError as exc:
        notify(f"**[{channel.upper()}] Long video NOT uploaded**: {exc} ({topic})")
        raise
    try:
        review_parts(final, work / "review")
    except Exception as exc:  # noqa: BLE001  (a review aid must never stop the video)
        print(f"[longform] No review clips ({exc})")
    if qa_warnings:
        notify(f"**[{channel.upper()}] Long video check**: {'; '.join(qa_warnings)} ({topic})")
    total = probe_duration(final) or sum(durations)
    print(f"[longform] Final video: {final} ({format_timestamp(total)})")
    problem = length_problem(total)
    if problem:  # hard floor: never upload a long video under 8:00
        notify(f"**[{channel.upper()}] Long video NOT uploaded**: it {problem} ({topic})")
        raise RuntimeError(f"Long-form video not uploaded: {problem}")

    chapters = build_chapters(titles, durations)
    description = f"{data['description'].strip()}\n\n{chapters}"

    photo = fetch_thumbnail_photo(data.get("thumbnail_query", ""), str(work / "thumb_photo.jpg")) \
        or frame_from_video(section_videos[0], min(3.0, durations[0] / 2), str(work / "thumb_frame.jpg"))
    logo = fetch_channel_logo(channel, str(work / "logo.jpg"))
    texts = (data.get("thumbnail_texts") or [data["title_a"]])
    thumb_stem = Path(final_name).stem  # keyword filename, same as the video's
    thumbs = [make_cover(photo, texts[min(i, len(texts) - 1)], v, channel, data,
                         str(work / f"{thumb_stem}-thumbnail-{v.lower()}.jpg"), logo)
              for i, v in enumerate(("A", "B", "C"))]

    video_id = upload_video(
        video_path=final, title=data["title_a"], description=description,
        tags=data.get("tags") or cfg.get("seo_tags", []), channel=channel,
        privacy_status="private", category_id=str(cfg.get("youtube_category_id") or "") or None,
        is_short=False,
    )
    thumb_set = set_thumbnail(channel, video_id, thumbs[0])
    saved = save_covers(video_id, thumbs)

    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(), "channel": channel, "topic": topic,
        "video_id": video_id, "title": data["title_a"], "title_b": data.get("title_b"),
        "duration_s": round(total), "words": script_words(data), "sections": titles,
        "thumbnail_texts": texts, "thumbnail_set": thumb_set, "covers": saved, "status": "private_for_review",
        "voice_provider": voice_provider(voices[0]), "cover_object": section_heroes[0],
        "footage": [r["id"] for r in footage_log],
    }
    if replaces:
        entry["replaces"] = replaces
    notes = craft_problems(data)               # what the rewrites didn't fix, so it is seen before it is scheduled
    entry["craft_notes"] = notes
    if handmade:
        entry["script_file"] = str(script_file)
        entry["script_source"] = "chatgpt_saved"
    else:
        entry["script_source"] = "api_research_draft_revise"
        entry["revised"] = bool((data.get("revision") or {}).get("applied"))
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    notify(
        f"**[{channel.upper()}] Long video ready for review (private)** — {data['title_a']} "
        f"({format_timestamp(total)})"
        + (f"\nFix before scheduling: {'; '.join(notes)}" if notes else "")
        + (f"\nFree voice used, ElevenLabs unavailable: {fallback_reason()}" if fallback_reason() else "")
        + f"\nhttps://studio.youtube.com/video/{video_id}/edit"
    )
    print(f"[longform] Uploaded PRIVATE for review: https://studio.youtube.com/video/{video_id}/edit")
    return entry


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Make one 8–10 minute long-form video (uploads private).")
    parser.add_argument("--channel", default="", choices=["", "finance", "tech", "luxury", "scheduled"],
                        help="'scheduled' picks today's channel (Mon Finance, Wed Tech, Fri Luxury)")
    parser.add_argument("--topic", default="", help="Defaults to an unused saved script, then the next fresh YAML brief")
    parser.add_argument("--script-file", default="",
                        help="Use a saved ChatGPT script (youtube/handmade_longform/...json) instead of the OpenAI API")
    parser.add_argument("--replaces", default="", help="Video id of a rejected private upload this one replaces")
    parser.add_argument("--place-covers", action="store_true", help="Only retry covers that didn't take")
    parser.add_argument("--topic-queue", action="store_true",
                        help="Show unused long-form inventory only; no API calls or uploads")
    args = parser.parse_args()
    if args.topic_queue:
        if args.channel == "scheduled" or args.topic or args.script_file or args.place_covers:
            parser.error("--topic-queue accepts only an optional named --channel")
        sys.exit(0 if show_topic_queue(args.channel) else 1)
    if args.place_covers:
        print(f"[longform] Covers placed: {place_pending_covers()}")
        sys.exit(0)
    channel = args.channel
    if channel in ("", "scheduled"):
        from zoneinfo import ZoneInfo
        channel = channel_for_weekday(datetime.now(ZoneInfo("America/Chicago")).weekday()) or ""
        if not channel:
            print("[longform] No long-form video scheduled today.")
            sys.exit(0)
        if longform_on_hold(channel):
            print(f"[longform] {channel} long-form is on hold (longform_on_hold in its config); skipping.")
            sys.exit(0)
    make_long_video(channel, args.topic.strip() or None, args.script_file.strip() or None,
                    args.replaces.strip() or None)
