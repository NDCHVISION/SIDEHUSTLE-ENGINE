# Growth upgrade, all three channels (Dec 23, 2026)

Owner's request: "maximize our youtube channels, so they get more followers and more value, better images using free resources".

## What was holding the channels back (YouTube Studio, last 28 days)

| | Finance | Tech | Luxury |
| --- | --- | --- | --- |
| Shorts views | 6.7K | 7.3K | 4.5K |
| Stayed to watch | 40.6% | 32.8% | 34.9% |
| Swiped away | 59.4% | 67.2% | 65.1% |
| Average watched | 48% | 50% | 48% |
| Subscribers from Shorts | +3 | +3 | +1 |

About 95% of those views come from the Shorts feed, where nobody sees the cover. The covers looked premium; the first second of the video was system type in a grey box over plain stock footage. Nothing in the videos ever asked for a subscription.

## What changed

1. **The first second.** The cover's look now opens the video: the hook set large in the channel's type from the first frame, over either a moving 3D object or the first shot. They switch every two days, and the log records which ran.
2. **The picture.** Every clip gets one brand grade. A Short asks for up to 14 clips, and none repeats while there are enough. Cuts land on words.
3. **The 3D objects.** 37 of our own, modelled in Blender (`scripts/heroes/build.py`), gold for Finance and Luxury, cyan for Tech. `youtube/heroes.py` picks by subject.
4. **Type and numbers.** Captions use the channel's type. Amounts and percentages count up large.
5. **Subscribe moment.** One small channel button at about two thirds of the way through, at the start of a sentence. The spoken "follow for more" line is gone.
6. **Sound.** Original music and effects made in code (`youtube/sound.py`), so no credits and no claims.
7. **Scripts.** The stake must come in the first six words, hooks must read with the sound off, ten shot searches instead of five.
8. **Topics.** 86 new ones in the lanes that already earned views.
9. **Long-form.** Designed covers in three layouts, a title card per part, the same grade.

The polish gate is untouched. If the new renderer fails on any video, the older one makes it.

## Pages: proposed text (not live; the owner approves)

All three "About" texts open with "Welcome to", which is the only line a visitor sees before "more". Tech still promises gadgets and AI tools, and no channel has a playlist.

**NDCH Finance**
> The number on paper is not the number you keep. NDCH Finance shows where the rest goes: the fees, the fine print, the tax line nobody explained, and the move that keeps more of it in your account.
>
> Paychecks. Credit cards. Car loans. Mortgages. Insurance. Retirement accounts.
>
> For education only. Not financial, tax or legal advice. Some links may earn us a commission at no cost to you.

**NDCH Tech**
> Your phone knows more than you think, and so does whoever gets hold of it. NDCH Tech shows what your devices give away, how the scams work, and the setting that shuts it down.
>
> Phones. Passwords. Scams. Wi-Fi. Cameras. Data brokers.
>
> For education only. Some links may earn us a commission at no cost to you.

**NDCH Luxury**
> Real wealth is quiet. NDCH Luxury goes inside the rooms where it lives: the hotels, the tables, the clubs, the houses, and the unwritten rules nobody says out loud.
>
> Old money. Five-star service. Watches. Private travel. Restraint.
>
> For education and entertainment. Some links may earn us a commission at no cost to you.

**Playlists** (two per channel, built from what is already live)

| Channel | Playlist | Holds |
| --- | --- | --- |
| Finance | Keep More of Your Money | paycheck, tax, card and fee videos |
| Finance | Before You Sign | insurance, car, mortgage and loan videos |
| Tech | Lock Down Your Phone | phone settings, SIM, photos, tracking |
| Tech | Know the Scam | bank calls, texts, QR codes, fake shops |
| Luxury | The Quiet Rules | old money, cash and cards, logos, homes |
| Luxury | Inside Five Stars | hotels, concierge, Michelin, clubs |

**Shorts to long videos.** Links in a Short's description can't be tapped. The one path that works is the "Related video" field in Studio, set by hand on each Short. Start with the strongest Short on each channel.

## How it will be judged

- Stayed to watch: from 33 to 41% toward 50%.
- Average watched: from about 48% toward 70%.
- 7-day median views per channel, by the rules in `docs/CADENCE_AND_TREND_RULES.md`.
- Everything shipped together, so the before and after is read as one package. Only the opening is a clean test, and it runs on a two-day switch so it stays separate from the Finance structure test (daily switch).
- Free-voice videos started Dec 21 and overlap this change. Read them apart where there are enough.
