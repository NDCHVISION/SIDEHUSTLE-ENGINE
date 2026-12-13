# 🚀 NDCH SIDEHUSTLE ENGINE

**Fully automated passive income system — bandwidth sharing + 3 AI-powered YouTube channels.**

Post 9 Shorts per day across Finance, Tech & AI, and Luxury niches — completely hands-off.
Every video is AI-written, AI-voiced, auto-edited, and cross-posted to TikTok & Instagram.

---

> 📚 **Books and printables (KDP and Etsy):** the master plan, with each step marked done or pending, is [`kdp_golden_coast/PLAN.md`](kdp_golden_coast/PLAN.md). What's live: [`kdp_golden_coast/STATUS.md`](kdp_golden_coast/STATUS.md). AI assistants: see [`AGENTS.md`](AGENTS.md).

> 📋 **Channel reviews:** Studio findings, posting plans and open action items live in [`docs/channel_reviews/`](docs/channel_reviews/). Latest: [2026-10-25](docs/channel_reviews/2026-10-25_channel_review.md).

## 💰 What This Does

| Stream | How It Works | Earning Potential |
|---|---|---|
| 📡 **Bandwidth Sharing** | Sells unused internet bandwidth via 7+ apps | $5–$400/month |
| 📺 **NDCH Finance** | 3 AI Shorts/day, RPM $25–$50 | $0 → $3,000+/month |
| 🤖 **NDCH Tech & AI** | 3 AI Shorts/day, RPM $12–$40 | $0 → $1,500+/month |
| 💎 **NDCH Luxury** | 3 AI Shorts/day, RPM $8–$15 | $0 → $800+/month |

The engine runs 3×/day automatically via GitHub Actions — **zero manual work after setup**.

---

## ⏱️ Income Timeline

| Month | Bandwidth | YouTube (3 channels) | Total |
|---|---|---|---|
| 1–3 | $5–25 | $0 (building) | **$5–25** |
| 4–6 | $20–80 | $0–180 | **$20–260** |
| 9 | $50–200 | $450–1,500 | **$600–1,700** |
| 12 | $100–400 | $1,400–5,300 | **$1,500–5,700** |
| 18 | $200–600 | $3,500–14,000 | **$3,700–14,600** |

> YouTube requires 1,000 subscribers + 10M Shorts views to monetise. Build audience first (months 1–6), then monetise + affiliate revenue bridges the gap.

---

## 🛠️ Setup Guide

### Step 1: Create Your Accounts

Sign up at each service — this is the only manual step:

**Bandwidth Apps (sign up once, earn forever):**
| Service | Link | What to note |
|---|---|---|
| Honeygain | https://r.honeygain.me/ | Email + password |
| EarnApp | https://earnapp.com/ | Dashboard UUID (format: `sdk-node-xxx…`) |
| Pawns.app | https://pawns.app/ | Email + password |
| PacketStream | https://packetstream.io/ | CID from dashboard |
| Peer2Profit | https://peer2profit.com/ | Email only |
| Repocket | https://repocket.co/ | Email + API key |
| TraffMonetizer | https://traffmonetizer.com/ | Token from dashboard |
| Bitping | https://bitping.com/ | Email + password |
| EarnFM | https://earn.fm/ | API key from account settings |
| ProxyRack | https://www.proxyrack.com/ | UUID from dashboard |

**AI & Content APIs:**
| Service | Link | Notes |
|---|---|---|
| OpenAI | https://platform.openai.com/api-keys | GPT-4o for scripts |
| ElevenLabs | https://elevenlabs.io/ | Realistic AI voice |
| Pexels | https://www.pexels.com/api/ | Free stock footage |
| Pixabay | https://pixabay.com/api/docs/ | Free stock footage fallback |

**Platform Accounts:**
- Create 3 **YouTube channels**: NDCH Finance, NDCH Tech, NDCH Luxury
- Create 3 **TikTok accounts** for each niche
- Create 3 **Instagram Business accounts** for each niche
- Create a **Discord server** (or use existing) + webhook for notifications

---

### Step 2: Get Your API Keys

#### OpenAI
1. Go to https://platform.openai.com/api-keys
2. Click **Create new secret key**
3. Copy the key starting with `sk-…`

#### ElevenLabs
1. Go to https://elevenlabs.io → sign in
2. Click your avatar → **Profile**
3. Copy your API key
4. Go to **Voice Lab** → clone or select a voice → copy the Voice ID (found in the URL or voice settings)

#### Pexels
1. Go to https://www.pexels.com/api/ → click **Get Started**
2. Your API key will be shown immediately after signup

#### Pixabay
1. Go to https://pixabay.com/api/docs/ → click **Get API key**
2. Copy the key from your account page

#### YouTube OAuth2
1. Go to https://console.cloud.google.com/
2. Create a new project → search for **YouTube Data API v3** → Enable it
3. Go to **Credentials** → **Create Credentials** → **OAuth 2.0 Client ID**
4. Choose **Desktop app** → download the JSON
5. From the JSON, copy `client_id` and `client_secret`
6. Run the OAuth flow once per channel to get a refresh token:
   ```bash
   pip install google-auth-oauthlib
   python -c "
   from google_auth_oauthlib.flow import InstalledAppFlow
   flow = InstalledAppFlow.from_client_secrets_file('client_secret.json', ['https://www.googleapis.com/auth/youtube.upload'])
   creds = flow.run_local_server()
   print('Refresh token:', creds.refresh_token)
   "
   ```
7. Repeat for each of the 3 channels and save the 3 refresh tokens

#### TikTok
1. Go to https://developers.tiktok.com/ → register as a developer
2. Create an app → enable **Content Posting API**
3. Complete OAuth flow for each TikTok account → save each access token

#### Instagram Graph API
1. Go to https://developers.facebook.com/ → create an app
2. Add **Instagram Graph API** product
3. Connect each Instagram Business account
4. Generate a long-lived access token for each account (valid 60 days, needs periodic renewal)

#### Discord Webhook
1. In your Discord server: **Server Settings** → **Integrations** → **Webhooks**
2. Click **New Webhook** → configure channel → **Copy Webhook URL**

---

### Step 3: Add GitHub Secrets

1. Go to your repo → **Settings** → **Secrets and variables** → **Actions**
2. Click **New repository secret** for each of the following:

| Secret Name | Value |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `ELEVENLABS_API_KEY` | Your ElevenLabs API key |
| `ELEVENLABS_VOICE_ID_FINANCE` | Voice ID for Finance channel |
| `ELEVENLABS_VOICE_ID_TECH` | Voice ID for Tech channel |
| `ELEVENLABS_VOICE_ID_LUXURY` | Voice ID for Luxury channel |
| `PEXELS_API_KEY` | Your Pexels API key |
| `PIXABAY_API_KEY` | Your Pixabay API key |
| `YOUTUBE_CLIENT_ID` | OAuth2 client ID |
| `YOUTUBE_CLIENT_SECRET` | OAuth2 client secret |
| `YOUTUBE_REFRESH_TOKEN_FINANCE` | Finance channel refresh token |
| `YOUTUBE_REFRESH_TOKEN_TECH` | Tech channel refresh token |
| `YOUTUBE_REFRESH_TOKEN_LUXURY` | Luxury channel refresh token |
| `TIKTOK_ACCESS_TOKEN_FINANCE` | TikTok token for Finance account |
| `TIKTOK_ACCESS_TOKEN_TECH` | TikTok token for Tech account |
| `TIKTOK_ACCESS_TOKEN_LUXURY` | TikTok token for Luxury account |
| `INSTAGRAM_ACCESS_TOKEN_FINANCE` | IG token for Finance account |
| `INSTAGRAM_ACCESS_TOKEN_TECH` | IG token for Tech account |
| `INSTAGRAM_ACCESS_TOKEN_LUXURY` | IG token for Luxury account |
| `DISCORD_WEBHOOK_URL` | Your Discord webhook URL |
| `HONEYGAIN_BEARER` | Honeygain Bearer token |
| `EARNAPP_BEARER` | EarnApp Bearer token |
| `PAWNS_BEARER` | Pawns.app Bearer token |
| `REPOCKET_APIKEY` | Repocket API key |
| `TRAFFMONETIZER_BEARER` | TraffMonetizer Bearer token |
| `M4B_HONEYGAIN_EMAIL` | Honeygain email |
| `M4B_HONEYGAIN_PASSWORD` | Honeygain password |
| `M4B_EARNAPP_UUID` | EarnApp UUID |
| `M4B_PAWNS_EMAIL` | Pawns email |
| `M4B_PAWNS_PASSWORD` | Pawns password |
| `M4B_PACKETSTREAM_CID` | PacketStream CID |
| `M4B_PEER2PROFIT_EMAIL` | Peer2Profit email |
| `M4B_REPOCKET_EMAIL` | Repocket email |
| `M4B_REPOCKET_APIKEY` | Repocket API key |
| `M4B_TRAFFMONETIZER_TOKEN` | TraffMonetizer token |

---

### Step 4: Set Up Bandwidth Stack

Run this once on your server/VPS (Ubuntu recommended):

```bash
# Clone the repo
git clone https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE.git
cd SIDEHUSTLE-ENGINE

# Install Python deps
pip install -r requirements.txt

# Export all your bandwidth credentials as environment variables
export M4B_HONEYGAIN_EMAIL="you@example.com"
export M4B_HONEYGAIN_PASSWORD="yourpassword"
# ... (add all M4B_ variables)

# Run the bootstrap
python bandwidth/agent_bootstrap.py
```

The bandwidth stack will:
- Clone money4band automatically
- Populate all app credentials
- Start all containers via `docker compose up -d`
- Print the dashboard URL: http://localhost:8081

To check health:
```bash
python bandwidth/health_check.py
```

To check earnings:
```bash
python bandwidth/earnings_monitor.py
```

---

### Step 5: Configure YouTube Channels

Channel configs are in `youtube/channels/`. They are pre-configured with:
- Niche-specific topic seeds
- 50 viral hooks per niche
- High-converting affiliate offers

To customise topics or add your own hooks, edit:
- `youtube/channels/finance.yaml` — Finance channel settings
- `youtube/channels/tech.yaml` — Tech & AI channel settings
- `youtube/channels/luxury.yaml` — Luxury channel settings

---

### Step 6: Test Your First Video

Run the pipeline locally before enabling automation:

```bash
# Install dependencies
pip install -r requirements.txt

# Install system deps (Ubuntu)
sudo apt-get install -y imagemagick ffmpeg fonts-dejavu-core

# Test one channel
cd youtube
python pipeline.py --channel finance

# Check the output in temp/ directory
```

The pipeline will:
1. Pick a viral hook and topic
2. Generate a GPT-4o script
3. Create an AI voiceover
4. Download stock footage from Pexels/Pixabay
5. Assemble a 45-second 1080×1920 MP4
6. Upload to YouTube, TikTok, and Instagram

---

### Step 7: Enable Scheduled Uploads

The GitHub Actions workflows are pre-configured and will start automatically once secrets are added.

**Schedules:**
- `daily_upload.yml` — Runs at **9am, 1pm, 6pm UTC** daily
- `earnings_report.yml` — Posts to Discord every **6 hours**
- `bandwidth_health_check.yml` — Checks containers every **30 minutes**

To trigger manually: **Actions** tab → select workflow → **Run workflow**

---

## 📊 Earnings Dashboard

Every 6 hours, a report is posted to your Discord channel:

```
💰 NDCH EARNINGS REPORT
━━━━━━━━━━━━━━━━━━━━━
📡 BANDWIDTH APPS
  ✅ Honeygain            $0.84
  ✅ EarnApp              $0.23
  ✅ Pawns.app            $0.41
  ✅ Repocket             $0.12
  ✅ TraffMonetizer       $0.18
  Subtotal:               $1.78

📺 YOUTUBE (est. from views)
  💹 NDCH Finance         $4.50
  💹 NDCH Tech            $2.20
  💹 NDCH Luxury          $0.80
  Subtotal:               $7.50

━━━━━━━━━━━━━━━━━━━━━
💵 TODAY TOTAL:           $9.28
📈 MONTHLY PROJ:         $278.40
🎯 VIDEOS POSTED:         9 today
━━━━━━━━━━━━━━━━━━━━━
```

To run the report manually:
```bash
python dashboard/report_generator.py
```

---

## 🔧 Troubleshooting

**Pipeline fails at script generation**
- Check that `OPENAI_API_KEY` is set and has billing credits
- The model is GPT-4o — ensure your account has API access

**No footage downloaded**
- Check `PEXELS_API_KEY` and `PIXABAY_API_KEY` are set
- The pipeline will still run with a black background if footage fails

**YouTube upload fails**
- Verify OAuth2 refresh tokens are valid (they don't expire but can be revoked)
- Check YouTube Data API v3 quota (10,000 units/day — each upload costs ~1,600)

**Video generation fails**
- Ensure `imagemagick` and `ffmpeg` are installed: `sudo apt-get install -y imagemagick ffmpeg`
- On GitHub Actions this is handled automatically

**Bandwidth containers not starting**
- Ensure Docker is installed and running: `sudo systemctl start docker`
- Run `docker compose ps` in `~/money4band` to check status
- Run `python bandwidth/health_check.py` to see which containers are down

**TikTok / Instagram uploads skipping**
- These are non-fatal — the pipeline continues without them
- Ensure the access tokens are set and not expired

---

## 📈 Scaling Guide

Once the system is running:

1. **Optimise with analytics** — After 30 days, the pipeline uses YouTube analytics to bias topics toward proven winners (70% analytics / 30% random exploration).

2. **A/B test titles** — Every upload runs an automatic A/B test. Losing titles are reverted after 24 hours. Winning title patterns are implicitly learned.

3. **Expand to more channels** — Add a new YAML file in `youtube/channels/` and corresponding hooks + affiliates files. Run `python pipeline.py --channel yourchannel`.

4. **More bandwidth nodes** — Run `agent_bootstrap.py` on additional servers/VPS instances for linear income scaling.

5. **Better voice quality** — Upgrade to ElevenLabs paid plan and select a premium voice for each channel.

6. **Custom thumbnails** — The engine includes watermarks and auto-captions. For Shorts, thumbnails matter less, but you can add custom thumbnail generation via Pillow in `generate_video.py`.

---

## 📁 Repository Structure

```
SIDEHUSTLE-ENGINE/
├── README.md                           ← This file
├── requirements.txt                    ← All Python dependencies
├── .github/
│   └── workflows/
│       ├── daily_upload.yml            ← 3x/day automation
│       ├── earnings_report.yml         ← Every 6 hours
│       └── bandwidth_health_check.yml  ← Every 30 min
├── bandwidth/
│   ├── agent_bootstrap.py              ← Zero-touch money4band setup
│   ├── earnings_monitor.py             ← Live balance polling
│   └── health_check.py                 ← Docker container watchdog
├── youtube/
│   ├── channels/                       ← Per-channel config YAMLs
│   ├── hooks/                          ← 50 viral hooks per niche
│   ├── affiliates/                     ← Affiliate offer YAMLs
│   ├── generate_script.py              ← GPT-4o script writer
│   ├── generate_voice.py               ← ElevenLabs / gTTS
│   ├── fetch_footage.py                ← Pexels + Pixabay
│   ├── generate_video.py               ← MoviePy assembler
│   ├── upload_youtube.py               ← YouTube Data API v3
│   ├── upload_tiktok.py                ← TikTok Content Posting API
│   ├── upload_instagram.py             ← Instagram Graph API Reels
│   ├── analytics_loop.py               ← YouTube Analytics
│   ├── ab_test.py                      ← A/B title testing
│   └── pipeline.py                     ← Master orchestrator
├── dashboard/
│   ├── earnings_tracker.py             ← Unified earnings summary
│   └── report_generator.py             ← Discord report poster
├── config/
│   ├── secrets.example.yaml            ← Template (no real values)
│   └── settings.yaml                   ← Runtime configuration
└── assets/
    └── music/                          ← Drop royalty-free BGM here
```

---

## ⚠️ Legal & Compliance Notes

- All content is AI-generated. Ensure generated scripts comply with YouTube's community guidelines.
- Affiliate links should comply with FTC disclosure requirements — add disclosures to video descriptions.
- TikTok and Instagram tokens need periodic renewal (Instagram: 60 days; TikTok: varies).
- Stock footage from Pexels and Pixabay is royalty-free for commercial use.
- Background music in `assets/music/` must be royalty-free (e.g. from YouTube Audio Library, Free Music Archive).

---

*Built with ❤️ by NDCH — automated passive income, running 24/7.*