# TikTok growth plan (NDCH Golden Studios, @ndchgoldencoast)

Set Dec 14, 2026 with the owner. Hard rules for anyone (person or AI) posting for this account. Change a rule only with a dated line in the change log at the bottom.

## Who buys (seniors mostly aren't on TikTok)

1. **Teachers** planning Black History Month (plan in early to mid January). Tags: #teachersoftiktok #classroomideas. Angle: "40 printable pages, ready for your bulletin board."
2. **Adult children and activity directors** buying for parents, grandparents, care homes. Tags: #caregiver #memorycare #seniorliving. Angle: "something my grandma can actually do."
3. **Adult colorers**. Tags: #coloringtok #adultcoloring #coloringtherapy.
4. **Black history learners** (edutainment). Lead with the surprising true story; every fact checked.

## Formats

- **Main: "Color History with me."** Real hands, real markers, phone overhead, 20 to 40 s sped up. One on-screen line in the first second that opens a story ("Flight schools wouldn't take her. So she went to France."), the story in short text lines while the page fills, no face or voice needed. One page = three posts: the story, a fast time-lapse, the finished page asking "what should I color next?"
- **Support: the animated videos** from `marketing/tiktok/` (about one a week), and word search challenges that invite answers in the comments.

## Rules

- **Never silent.** Marker sound (ASMR), a trending sound, or the narrated version.
- **Search words in the first second and the caption** ("Black History coloring pages", "printable"). People search TikTok like Google.
- **Complete coloring only.** Every shape gets a deliberate color: lips, lenses, earrings, small gaps and hair highlights included. Anything left white has to be meant (teeth, eye whites). `make_tiktok_bhc.py` colors small shapes from their surroundings; still look at the finished frame at full size, face first, before posting.
- **Only clean pages.** A page the owner flags (Dr. Charles Drew, Dec 14) is not used until it is redone through `coloring/ROUTINE.md`.
- **Captions:** story hook, one question to drive comments, the shop name, 💪, 10 to 12 hashtags across the four buyer groups, no em dashes, no heart emojis, no posting-cadence promises.
- **Rhythm:** at least 4 posts a week, daily from mid January through February. Evening slot (7:00 PM CT) until the account's own analytics say otherwise.
- **Judge on** saves, profile visits and Etsy visits from TikTok (Etsy Stats, traffic sources), not likes.

## Timeline

- **Now to Dec 31:** launch set (`tiktok/CAPTION.md`), film the first "Color History with me" videos.
- **Early January:** EIN for NDCH Enterprises LLC, then Business account and the Etsy link in the bio. Teacher angle starts.
- **Mid January to February:** daily posts; gift angle for families in February.

## Change log

- 2026-12-14: plan set; Drew page dropped; small-shape fill added to the coloring videos after the owner flagged uncolored lips, lenses and highlights.
- 2026-12-14: coloring videos get a ground color below the horizon (Coleman stood in the sky) and soft shading on every shape; owner asked whether the flat fill was intentional (it was not).
- 2026-12-15: every shape of one object gets that object's color (owner flagged half-beige engine and beige jacket panels as kid-like); unnamed shapes no longer default to beige on Coleman; specks down to 4 px are filled. Rule: before posting, check the finished frame object by object, not just face first.
- 2026-12-15: every Color History post gets a custom cover from `tiktok/make_cover.py` (COLOR HISTORY #N, name, finished page, NDCH logo, all inside the profile grid's 3:4 crop) so the profile reads as a series.
- 2026-12-15: first post live on @ndchgoldencoast (Coleman, narrated). Every post: custom cover, Disclose post content > Your brand ON, AI-generated content label ON. Check the account name in the preview before posting (it was once signed in to the shop account).
- Dec 15, 2026: Chisholm sign set to B (red sign) for feed contrast; necklace split-color fixed (all pearls one cream). Word search and Chisholm both narrated with the Color History bed. Rule reinforced: before release, zoom in on every object and confirm each is one color.
- Dec 15, 2026: word search video now shows the 9 words under the grid, struck through as found. A pause-and-find caption needs the list on screen.
- Dec 15, 2026: owner flagged the layout as off-center. Both video scripts were centered at x=480 on a 1080 frame (60 px left); now x=540, with the word grid shrunk to 60 px cells so it stays clear of TikTok's right-side buttons. Also removed the Dr. Drew page from the '40 legacy scenes' card (swapped for Coleman). The Coleman post already live still has both issues; leave it. Check before release: content center = 540 ±5 px, and no flagged page anywhere in a video.
- 2026-12-19: first numbers (TikTok Studio). Coleman (Dec 15): 135 views, 7 likes, 1 comment, 4 saves, 0 shares, avg watch 3.5 s of 21, 2.1% full, 98% For You, 0 follows. Word search (Dec 17): 74 views, 1 like, avg watch 2.2 s, 0% full. Chisholm (Dec 19) just live. Both lose most viewers at 0:01: the opening, not the topic, is the bottleneck. Saves (4 on Coleman) are the one good signal. No ad spend yet. First comments on word search and Chisholm posted late (Dec 19, reminders fired 2 days late). Next test, one variable: open on motion with the payoff (colored face / found word) in frame 1.
- 2026-12-19: opening test starts with Color History #3 (Tubman): `OPEN=payoff` puts the finished color page in frame 1, drains it in 0.5 s, then fills; everything after 7 s unchanged. Compare its avg watch time and 0:01 drop against Coleman (3.5 s) and Chisholm.
- 2026-12-19: owner switching @ndchgoldencoast to a Business account for the bio link to the Etsy shop (TikTok Shop not used: digital printables are prohibited there, paperbacks are Amazon's). Captions move to "link in bio" once it's live. Pinterest added as the second channel (`marketing/pinterest/`), linking each pin straight to its listing.
