# Channel Review — 2026-10-25

Snapshot of YouTube Studio data and repo findings, so a person or agent can pick up where this review left off. Numbers are from YouTube Studio on 2026-10-25 (last 28 days = Sep 27 – Oct 24, 2026) unless noted.

## Channels and links

| Channel | Link | Notes |
|---|---|---|
| NDCH Vision (main, NVS series) | Studio: https://studio.youtube.com/channel/UCEZzjIoyiGYxBpO5d5SopeA/analytics/tab-overview/period-lifetime | Philosophy/motivation Shorts. Posted manually, not by this engine. **Current focus.** |
| NDCH Finance | Example Short: https://www.youtube.com/shorts/CNqtZ8IJX0Q | Posted by the engine on 2026-10-24 ("Your Insurance Deductible: The Hidden Truth"). Engine is posting daily. |
| NDCH Tech | https://www.youtube.com/@NDCHTech | Posted by the engine daily. |
| NDCH Luxury | — | Posted by the engine daily. |

TikTok and Instagram: accounts not created yet, so `tiktok_ok` / `instagram_ok` = false in `pipeline_log.jsonl` is expected, not a bug.

## NDCH Vision (main) — Studio findings

- Last 28 days: 61 views, 25 engaged views, 0.1 watch hours, +1 subscriber (7 total). Views down 95% vs. the prior 28 days.
- Traffic: Shorts feed 82.0%, YouTube search 9.8%, direct/unknown 4.9%.
- Viewed vs. swiped away: **30.5% stayed, 69.5% swiped** — the main problem to fix.
- Geography: United States 73.8% of views. Schedule in US time (not India).
- Devices: mobile 72.4%, computer 14.1%, TV 12.0%.
- "When your viewers are on YouTube": not enough data yet. No data-backed best posting time exists for this channel yet.
- Newest Short, 022 | THE STATUE (Oct 23): 55 views in first 2 days, ~45–49% average viewed, 4 likes. Best retention in months; older NVS posts held 2–13% this period.
- Lifetime top Shorts: NVS_018 GRAVITAS 1,106 · NVS_005 FOSSIL 247 · NVS_002 OUTLAST 215 · NVS_004 ANVIL 175 · 020 SECOND MOVE 137 · NVS_008 CALLUS 123.
- The May–June stretch (a post every ~2 days) produced most winners; results fell when gaps grew to 1–4 weeks.
- Housekeeping: NVS_011 COVENANT is published twice (Jun 13 and Aug 18). 023 AXIOM is still a draft.

### Posting plan to test (6 weeks)

- Tue / Thu / Sat at ~11:30 a.m. Central, scheduled in advance.
- Every 2 weeks check Studio → Analytics → Audience → "When your viewers are on YouTube". Once it shows data, move to the darkest hour.
- Track per Short: stayed-to-watch % and average percentage viewed.

### Levers ranked above posting time

1. First 2 seconds: open on the strongest image or line, not a title card.
2. Keep the "0XX | WORD #motivation" format with a one-line caption (THE STATUE) over long NVS descriptions.
3. Compare GRAVITAS's retention curve and stayed-to-watch rate against a weak post (e.g. NVS_016 CAGE) and reuse what its opening did.

## Engine (this repo) findings

- **A/B title data is unusable.** All 501 evaluated entries in `pending_ab_tests.json` show 0 views. `youtube/ab_test.py` notes that failed view lookups used to be recorded as 0, so past "winners" and reverts were blind. Re-verify the current refresh tokens include `youtube.readonly` and confirm new evaluations return real counts.
- `pending_ab_tests.json` has no Finance entries after September even though Finance uploads daily per `pipeline_log.jsonl` — check why Finance stopped being registered for A/B tests.
- Hook/topic mismatch example: CNqtZ8IJX0Q (insurance deductible topic) used the hook "The investing secret the banks don't want you to know...". Hooks should match the topic.
- Cadence mismatch: `config/settings.yaml` says 3 videos/day at 09/13/18 UTC; `.github/workflows/daily_upload.yml` runs once a day at 14:00 UTC (9 a.m. Central). Decide which is intended.
- Upload category is `22` (People & Blogs) in `youtube/upload_youtube.py`; `27` (Education) fits Finance and Tech better.
- **Security:** `.env.local` (Upstash Redis token) and `client_secrets.json` (Google OAuth client secret) are committed. Rotate both, remove them from git, and add them to `.gitignore`.

## Finance / Tech / Luxury — public view counts (2026-10-25)

| Channel | Subs | Public videos | Uploads logged in `pipeline_log.jsonl` | Recent views |
|---|---|---|---|---|
| NDCH Luxury | 35 | 118 | 184 | Recent explainer topics 0–12 views each |
| NDCH Finance | 2 | 21 | 153 | Recent proof-style Shorts 40–141 views |
| NDCH Tech | 2 | 19 | 184 | 0–8 views each |

- **Missing uploads:** the log records far more successful uploads than each channel shows publicly (Finance 153 vs 21, Tech 184 vs 19). Check Studio for private, deleted or removed videos.
- **Luxury's winners were status-tension titles:** "Things Poor People Buy That the Wealthy Avoid" (841), "Purchases Rich People Avoid" (450), "How the Rich Network Differently" (230), "Why Genuine Luxury Never Shows Its Logo" (216), "Inside a $50K Hotel Room: What They Don't Tell You" (192). Recent topics shifted to product explainers (bespoke shirts, rail travel, mattresses) and fell to near zero.
- **Finance's newer topics (deductibles, tax brackets, debt payoff) are the best-performing engine content right now.**
- **Tech has no clear angle.** Hook examples in `youtube/hooks/tech_hooks.txt` are money-hustle claims ("make $500 in one day") paired with consumer-tech explainers.
- Hooks: `pipeline.py` picks an example hook from a ~50-line pool per channel and passes it in "inspiration" mode, so scripts are nudged toward the example's tone even when it doesn't fit the topic.

## Next steps (one at a time)

1. NDCH Vision main channel — first-2-seconds review and the 6-week schedule. **(in progress)**
2. Security: rotate and remove the committed secrets.
3. A/B testing: confirm real view counts are read; restore Finance registration.
4. Finance/Tech/Luxury: pull real Studio numbers per channel and pick a posting slot from each channel's own data.
5. Cadence and category settings.
6. TikTok/Instagram: create accounts when ready, then test cross-posting.

## Changes shipped (2026-10-25 / 26)

- New opening-line pools for all three channels; Luxury topics back on the status-tension angle; Tech narrowed to a protect-yourself lane; trending topics off for Tech and Luxury.
- Script prompt: first line must be concrete and recognizable (the GRAVITAS lesson); script returns five b-roll searches.
- Stock footage: b-roll searches first, 12 candidates per search, max 2 clips per search per video, no clip reused within a channel's last 40 uploads, resolution floor, `youtube/footage_blocklist.txt`, and per-upload clip provenance in `pipeline_log.jsonl`.
- Upload category per channel (`youtube_category_id`): Finance and Tech → 27 Education, Luxury stays 22.
- Cadence settings now match reality: 1 Short per channel per day at 14:00 UTC.
- "Proven winners" topic tier now maps winning keywords onto specific library topics instead of shipping one-word topics.
- A/B Test Evaluator workflow also refreshes `analytics_<channel>.json` every 6 hours.

## Owner action items (only the account owner can do these)

1. **Re-authorize all three channels** (fixes A/B title tests and analytics). Confirmed cause: every view lookup returns 403 "insufficient authentication scopes" because the stored refresh tokens are upload-only.
   - On your computer, in the repo folder with `client_secrets.json`: `python youtube/get_refresh_token.py --channel finance`
   - Sign in, pick the NDCH Finance channel, copy the printed token.
   - GitHub → repo Settings → Secrets and variables → Actions → update `YOUTUBE_REFRESH_TOKEN_FINANCE`.
   - Repeat for `tech` and `luxury`. Then Actions → A/B Test Evaluator → Run workflow to confirm views are read.
2. **Rotate exposed keys** (do this before step 1 so the new tokens use the new secret):
   - Google Cloud Console → Credentials → the OAuth client → add a new client secret, update `YOUTUBE_CLIENT_SECRET` in GitHub and your local `client_secrets.json`, then disable the old secret.
   - Upstash console → reset the REST token → update `UPSTASH_REDIS_REST_TOKEN` in GitHub and in the Vercel project env.
   - Then remove `.env.local` and `client_secrets.json` from the repo (keep local copies).
3. **Check repo access:** GitHub → repo Settings → Collaborators; remove anyone who shouldn't have write access.
4. **Channel descriptions** (YouTube Studio → Customization → Basic info):
   - Finance: "Money, explained in under a minute. How interest, taxes, credit, debt and insurance actually work, with the math shown and no hype. New Short every day. ndchvision.com"
   - Tech: "Your phone, apps and smart devices are doing more than you think. One setting or habit at a time, protect your privacy and your accounts. New Short every day. ndchvision.com"
   - Luxury: "What the wealthy do differently: how they spend, wait, network and live, and what you can take from it. New Short every day. ndchvision.com"
5. **Playlists by series:**
   - Luxury: Rich vs. Everyone Else · Old Money Rules · Inside the Ultra-Rich
   - Finance: Money Math · Debt & Credit · Taxes & Insurance
   - Tech: Lock Down Your Phone · Spot the Scam · What Your Devices Know
6. **Pinned comment on Luxury's top Shorts:** "The wealthy don't just spend differently. They manage money differently. That side lives on @NDCHFinance."
7. **Main NDCH channel:** unlist the duplicate NVS_011 COVENANT (Aug 18); rewrite 023 AXIOM's opening before publishing; post Tue/Thu/Sat ~11:30 a.m. Central.

## Check-in 2026-10-27 (first uploads with new hooks/topics/footage)

Public views about 24 hours after the Oct 26 uploads:

| Channel | Oct 26 Short | Views | Recent comparison |
|---|---|---|---|
| Finance | The Tax Flow in Small Businesses Explained | 21 | Oct 25: 2 · Oct 24: 147 · earlier: 40–91 |
| Tech | Why Passkeys Will Replace Passwords Soon | 12 | Oct 25: 7 · best recent: 21 · several at 0–2 |
| Luxury | The Surprising Preference of Billionaire Homes | 1 | Oct 25: 2 · recent explainers: 0–7 |

- Tech is up from its usual 0–7; Finance is in its normal range; Luxury hasn't moved yet.
- Luxury's title was the weaker A/B variant ("The Surprising Preference of Billionaire Homes"); vague titles like this are a likely drag.
- The Oct 26 example openers were unrelated to their topics; fixed on Oct 27 (topic-matched opener selection).
- Oct 27 Daily Upload did not run: GitHub Actions blocked by account billing/spending limit. No new Shorts until billing is fixed or minutes reset Nov 1.
- Studio retention data was not available (Studio is blocked to the browser tools).
