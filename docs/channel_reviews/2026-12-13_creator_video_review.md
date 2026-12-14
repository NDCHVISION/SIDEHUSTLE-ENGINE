# YouTube growth review: 29 creator videos applied to NDCH channels

Date: Dec 13, 2026. Applies to NDCH Finance, NDCH Tech, NDCH Luxury (SIDEHUSTLE-ENGINE) and NDCH @ndchvision (DreamForge hub).
Related: link this from the hub's `GROWTH_PLAYBOOK.md`.

## How this was read

- **Full transcripts (11):** Chiamaka Okoli (settings), Adam Ivy (9 settings), MonomoTime (channel reviews), Lasha Layy (4,000 hours), Arnas St (10 things after upload), mr miro (monetized in 7 days), vidIQ (first 1,000 subs), Romayroh (faceless 2026), Murray Frost (7 mistakes), George Clicks (Claude + Remotion channel), Nafay 3D (Claude Shorts skill, in Hindi/Urdu).
- **Chapters and description only (18):** the rest. I left out the niche-list videos (Ermic YTA x2, One Person Business 27 niches), the testimonial (WannerAcademy), Money Talk With Leon (digital products, not YouTube) and Buildsplain (114 views, PDF behind a subscribe wall, title copied from George Clicks). They add nothing the others don't cover.
- **Checked against:** the hub's `GROWTH_PLAYBOOK.md` and `docs/CADENCE_AND_TREND_RULES.md`, this repo's code (`youtube/upload_youtube.py`, `youtube/longform.py`, `youtube/variety.py`) and `docs/channel_reviews/`, plus the standing rules on file.
- Most of these creators sell courses. Treat a claim as solid only where YouTube's own guidance or several unrelated creators agree on it.

## Already done (no action)

| Tactic from the videos | Where it already lives |
|---|---|
| Upload private or unlisted, never straight to public (Adam Ivy, Arnas, Murray) | Long-forms upload private and you publish them yourself |
| Descriptive, keyword file name before upload (Chiamaka) | Standing repo rule for every NDCH-family upload |
| Win the first second; track "stayed to watch" (mr miro, vidIQ) | Hub hook rules, `hook-lab`, 60% stayed-to-watch target |
| Find ideas from small-channel outliers (Murray, George, vidIQ) | `hook-lab` section 8 `outlier_scan.py` (3x channel median) |
| Link each Short to its full video, file it in a playlist (Lasha, Murray) | Hub cadence rule 8 (Dec 12) |
| Hashtags play a small role (mr miro) | Playbook already says so |
| Quality check before publishing (Romayroh, Arnas) | Gemini review loop, pre-release polish rule |
| Your own style, not a copy (George, mr miro) | DreamForge style rules, THE CIRCUIT, photoreal REALMS |

## Do now: ranked by impact

### 1. The bar doubles on Feb 1, 2027, so protect every watch hour
Confirmed by YouTube's blog: from Feb 1, 2027, a new channel needs 1,000 subscribers plus **8,000 watch hours in 365 days or 20M Shorts views in 90 days** (currently 4,000 hours or 10M views). Channels already in YPP keep their status. The lower fan-funding tier (500 subs + 3,000 hours or 3M Shorts views) stays the same.
- **No more culls.** The Nov 22 cleanup (`2026-11-22_low_view_cleanup.md`) made 55 Shorts with under 30 views private. Those were Shorts, so no watch hours were lost, and their roughly 1,000 views barely matter for the Shorts route. Leave them as they are, but don't repeat it, especially on long-forms.
- **Drop the "cull low-view videos" part of the consolidation idea.** Deleting a video, or setting it to private, removes its watch hours from the count (Arnas, Murray). Re-uploading the same file starts it from zero and leaves duplicates that a reviewer reads as repetitive content (Arnas, mr miro). If a video embarrasses the channel, take it out of playlists and the home tab but keep it public.
- Shorts views don't count toward watch hours. For a channel aiming at the hours route, the weekly long-form is the work that moves the number.
- **Check:** each channel's current YPP progress in Studio > Earn. If any channel can realistically reach 4,000 hours and 1,000 subs by Jan 31, that's worth a sprint. Otherwise plan to 8,000.

### 2. Reused/inauthentic content is the biggest risk for an automated engine
YouTube's July 2025 policy calls mass-produced or repetitive content "inauthentic," and it doesn't get paid (Arnas, mr miro). A YPP reviewer checks the channel's theme, most-viewed, newest and top-watch-time videos, plus titles, thumbnails, descriptions and the About section (mr miro, citing YouTube's published reviewer list).
- **The cross-channel topic rotation is the exposure.** If the same topic reaches Finance, Tech and Luxury with near-identical scripts or visuals, that's the pattern the policy targets. Every rotated topic needs its own script, angle and visuals per channel. Never re-cut the same render.
- **Build a review gate into the engine (missing today):** `youtube/variety.py` removes repeated topics within one channel, but nothing compares scripts across Finance, Tech and Luxury. Before any upload, compare its script against the last 30 days of scripts on all three channels, and fail it above a similarity threshold.
- **Prepare the appeal now.** A rejection allows an appeal within 21 days through a private/unlisted video under 5 minutes showing how the content is made. mr miro was accepted 3 hours after appealing. Your process is a strong appeal: Perplexity research, ChatGPT script and revision, your own review, code-built visuals, Gemini critique, your cover fixes. Record it once and keep it in the repo.
- **Before applying:** open each channel as a stranger would and check the six things the reviewer sees.

### 3. One clear lane per channel (this affects the consolidation decision)
YouTube labels each new video by what it is about (mr miro calls it a "semantic ID", from YouTube's own research) and tests it first on people who watch similar videos. Topic-hopping leaves YouTube unable to place the channel (mr miro, Arnas, vidIQ, Murray).
- Write one line per channel in the form vidIQ uses: **"I help [who] get [what]."** Every video must fit it, and anything that doesn't belongs on another channel.
- **On folding Finance and Luxury into Tech:** this pushes against one lane. If you still consolidate, the merged channel needs one sentence that honestly covers all of it, and the 7-day rotation results should show the merged topics drawing the same viewers. Otherwise keep the channels separate.

### 4. Turn off "Notify subscribers" for anything outside a channel's lane
The first viewers YouTube shows a video to are partly your own subscribers, and how they react steers everything after (Adam Ivy lost a video this way). During the rotation experiment, a Luxury topic posted on Finance is first shown to Finance subscribers who didn't sign up for it.
- Uncheck **Publish to subscriptions feed and notify subscribers** on every off-lane or experimental upload. **The engine doesn't set this today:** `upload_youtube.py` calls `videos.insert` without `notifySubscribers`, so every upload notifies subscribers. Fix: pass `notifySubscribers=False` whenever the topic's home channel differs from the channel it's uploading to (rotation uploads).

### 5. Channel and upload settings checklist (verify each, all three channels plus NDCH)
- Made for kids: **No**. Every upload already sets `madeForKids: False` and `selfDeclaredMadeForKids: False` (done). Confirm the channel-level default in Studio too (Settings > Channel > Advanced settings).
- Upload defaults: visibility Private (already the practice; set it as the default anyway).
- Altered/synthetic content box: check it **only** when AI shows a realistic real person, place or event. Scripts written with AI or stylized animation don't need it (Murray).
- Automatic chapters: **off**. `youtube/longform.py` already writes chapters into each long-form's description (done). Remaining step: word each chapter title as a search phrase, since Google indexes chapters (Adam Ivy).
- Featured places / automatic concepts: off.
- Comments: block links from new commenters; add a blocked-words list for the spam patterns you see.
- Home tab: newest long-forms first; Shorts not in the top row on long-form channels; no stale playlists up top. Set a **trailer for non-subscribers** (the video that has earned the most subscribers) and a **featured video for returning subscribers** (the newest) (Chiamaka, Adam Ivy, Amplify Views).
- Auto-dubbing: your call. The channels target the US, so leaving it off is consistent.

### 6. Don't touch a video for its first 48 hours
- **Nobody opens the public link in the first 24 hours:** not you, not a review bot, not a group chat. The first viewers' behavior is what YouTube learns from. Do all checking on the file or while the video is still private (Arnas). Add this to the engine's release notes.
- **No title or thumbnail change within 48 hours.** After that, change one thing at a time and log the date so the click-through rates can be compared (Arnas). If a video is picking up views, leave it alone even if its click-through rate looks low (Murray).
- Judge a video against similar videos on the same channel over 7 days, not on day 1. This matches the 7-day rule you set for the rotation experiment.

### 7. Script structure for long-forms
- **Packaging relay (vidIQ):** the thumbnail grabs attention, the title adds who it's for, and the first spoken line confirms what was promised. The opening line restates the title's promise; no channel intro or recap (Murray).
- **Something new every 10 to 15 seconds** to stop drop-off mid-video (mr miro). Make it a script-lint rule.
- **No goodbye outro.** End by naming one specific next video and why to watch it, and add an end-screen element pointing to it (Murray, Adam Ivy). Leaving every long-form without an end screen wastes the session time YouTube rewards. The engine sets no end screens, and the YouTube API can't, so add one in Studio when you publish each long-form (your review step already happens there).
- **Place a question halfway through** that invites comments; the answers seed later topics (Lasha Layy).

### 8. Finance and Tech: lead with timely, new information
Romayroh, who runs faceless news channels, says YouTube now rewards "net information gain": a video adds something YouTube doesn't already have. A recycled evergreen list competes with thousands of AI copies; a timely story doesn't. This is his reading, not YouTube's wording. It does match the reused-content risk in item 2.
- Trial a news lane on NDCH Finance or Tech: a market, rule or product change from the last 48 hours, with your angle on it. Perplexity research already fits this.
- Finance news must be accurate and sourced. A wrong number on a money channel does lasting damage.
- Search-first titles for the early videos on a channel: the exact phrase people type (vidIQ, Lasha Layy). Example: "How to build an emergency fund on a $40K salary" rather than "The money rule nobody tells you".

### 9. For the next new channel (the fresh-channel test, NDCH LEDGER style)
- **Content wall:** hold the first 3 connected videos and release them on the same day, so a new viewer can go straight from one to the next. Then keep a steady cadence. More than 3 at once starts to look like spam (vidIQ).
- **Warm up the account** for 2 to 3 days by watching, liking and commenting in the niche like a normal viewer before the first upload (mr miro, Chris Barrera). The evidence is anecdotal, but it costs nothing.
- **Give it 40 videos** before judging the niche. Switching after 2 or 3 videos is the most common way new channels die (vidIQ, Arnas).

## One correction to an existing rule

The Dec 12 rule setting best posting times for every platform is fine as a habit, but don't read performance gaps as timing. mr miro quotes YouTube's Shorts lead saying posting time isn't something to optimize except for news. The hub's own cadence notes already say YouTube doesn't rank on how often you upload. When one post outperforms another, check the hook, the topic and the first 24 hours (item 6) before blaming the time slot.

## Worth borrowing for the pipeline

- **Style trial (George Clicks):** render the same 10-second test in 5 styles and pick one that no competitor uses. That's cheap with THE CIRCUIT / Remotion and fits the faceless channels' need for a signature look.
- **Daily Shorts on autopilot (Nafay 3D, 1.16M views):** a Claude skill plus a scheduled task and a Zapier YouTube connector posting public every day. **Don't adopt the auto-public part.** It breaks your private-first rule and the 24-hour rule, and it's exactly the mass-produced pattern in item 2. The idea worth taking is a reusable style sheet built from screenshots, which your skills already do.

## Sources
- YouTube Partner Program 2027 changes: https://blog.youtube/news-and-events/youtube-partner-program-updates-2027-new-opportunities-earn/
- Videos reviewed (29): KzkQFkfPOkE, CghjIJ3wdZA, QteAveC6Eqo, buXM-7wLVxo, UI2v6vQLrAc, pQqp7zJZlq8, 3CmlPFo9fmA, zxFZE_-w54Y, YDFGgr3fiQg, zg8DTG3_wc0, O2wjI9I3KcM, E690vB3Pw78, OCLCfLZe_j4, unOIZ85d8Lk, LP1s9K8GddY, 8be-uJI20jE, KGhM-D4uOrU, FhMa06dLt4s, TEODVm-aCTc, xhQCXRfZgWg, O_am14xr-Wg, n1N_ZIP5x3M, GrFez9F0TF4, v_poyKo4prk, rtZtlp0yujg, fIanuY2psp4, xKDHbRca_gk, vhCKD9hQzhM, ovrotCcUsDc (all at youtube.com/watch?v=ID)
