# Astra Shorts trial kit (Phase 0 of docs/ASTRA_PLAN.md)

Goal: find out whether GPT-6.3 Astra can point at the real swipe-away moments in NDCH Finance, Tech and Luxury
Shorts. If it can, it earns a slot as a second eye after `youtube/polish_gate.py` (Phase 1). If it can't, stop here.
Cost: nothing beyond the ChatGPT plan. Time: about 30 minutes.

Index of every ChatGPT agent brief: hub `docs/chatgpt-agents/README.md`.

## Pick the 5 Shorts (YouTube Studio)

`analytics_*.json` only holds channel averages, so pick in Studio: Analytics > Content > Shorts, sort by
**Average percentage viewed**, last 28 days, Shorts with at least 300 views (fewer is noise).

- 2 best and 2 weakest by average percentage viewed, from any of the three channels (at least two channels in the
  five).
- 1 recent Short the polish gate held (the HOLD message in Discord names it; the file is in that run's artifacts).
  If none was held in the last two weeks, use the newest Short instead.

For each, write down privately (never in the ChatGPT chat): channel, title, average percentage viewed, and from
the Studio retention graph the **second where the steepest drop happens** after the first 2 seconds.
Download each file (Content > ⋮ > Download).

## ChatGPT setup

New chat, model **GPT-6.3 Astra**, highest thinking level, not inside any project. Blind: no titles, views,
channel names or retention numbers in the chat. One Short per message, all in one chat, in a shuffled order.

## Message 1 (paste as is, no file)

```
You are a short-form retention analyst for faceless YouTube Shorts about money, tech safety and the cost of luxury, for a US audience. I will send five Shorts, one per message. Watch each one fully with sound, then answer in this format:

1. Swipe-away moments: up to 3 timestamps (m:ss.s) where a typical US viewer would most likely leave, the strongest first. For each: what is on screen and in the audio at that moment, and why it loses people (stalled visual, voice gap, slow setup, payoff already given, text too small or late, repetition, music fighting the voice).
2. Opening: does the first 1.5 seconds stop the scroll? Yes or no, and why in one line.
3. Faults: up to 5 visible or audible faults with timestamps (frozen or black frames, voice and picture out of sync, on-screen text that contradicts the voice, unreadable captions, audio clipping or dead air), each with one fix an editor working in code (ffmpeg, Python) can make.
4. Confidence: high, medium or low, and what you could not judge.

Do not invent problems. If a section works, say so in one line. Reply to this message only with "Ready".
```

## Messages 2 to 6

Attach one Short and write only: `Short 1 of 5.` (then 2 to 5).

## Score it (write the decision rule before reading the answers)

For each Short, a **hit** = Astra's first or second swipe-away timestamp lands within 2 seconds of the steepest
drop on the Studio retention graph. The held Short scores a hit if Astra's faults include the reason the gate held
it.

- **3 or more hits of 5:** Astra points at real drop points more often than not. Go to Phase 1 (second eye in
  the polish gate, retention autopsy), with the owner's yes on API spend.
- **2 or fewer:** stop. Note it in `docs/ASTRA_PLAN.md` and keep the ChatGPT-only use for hand checks.

## Record

Results go in `docs/ASTRA_TRIAL_<date>.md`: one row per Short with channel, average percentage viewed, Studio drop
second, Astra's top two seconds, hit or miss, and any fault Astra found that `polish_gate.py` and `final_qa.py`
don't check. Faults that repeat across Shorts go to the owner as candidate gate checks (one change at a time,
`docs/CADENCE_AND_TREND_RULES.md`). Astra can add holds, never remove one.
