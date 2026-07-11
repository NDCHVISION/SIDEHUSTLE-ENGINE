# Current System Map

Verified directly against code and live GitHub configuration on `feat/ndch-media-engine-v2` (branched from `main` @ `b45c066`), 2026-07-10. Where this document confirms a prior audit claim (`audit/youtube-evidence-and-visual-forensics`), it's marked **[confirmed]**. Where it corrects or extends the prior audit, it's marked **[new]**. Per this mission's instructions, no code-related claim below was taken on the prior audit's word alone — each was re-read from source or re-checked against live GitHub Actions secret names in this session.

## 1. Provider reality check — what's actually funded (verified via `gh secret list`)

This is the single most consequential Phase 0 finding, and it wasn't in the prior audit.

| Provider | Secret present? | Actual role | Status |
|---|---|---|---|
| OpenAI (GPT-4o) | ✅ `OPENAI_API_KEY` | Script generation (`generate_script.py`) | **Live, paid, in use** |
| ElevenLabs | ✅ `ELEVENLABS_API_KEY` + 3 voice IDs | Voice-over (`generate_voice.py`) | **Live, paid, in use** — `VOICE_MODE: premium` is hardcoded in the workflow, so ElevenLabs is attempted on every video, not just a subset |
| Pexels | ✅ `PEXELS_API_KEY` | Stock footage (`fetch_footage.py`) | **Live, free, in use** |
| Pixabay | ✅ `PIXABAY_API_KEY` | Stock footage fallback | **Live, free, in use** |
| YouTube OAuth (×3 channels) | ✅ all present | Upload | **Live** |
| Upstash Redis (KV) | ✅ both vars | Dashboard data | **Live** |
| Discord webhook | ✅ | Notifications | **Live** |
| **PiAPI / Kling (AI video)** | ❌ **absent** | AI-generated footage (`generate_ai_footage.py`) | **[new] Never configured. Every one of the 276 videos in the prior audit's dataset used stock footage or a hard failure — Kling has never run in this production system, ever.** This resolves the prior audit's Open Question D ("cannot determine from code alone whether PIAPI/Kling is functioning") — it's not a question of functioning correctly, it never ran at all. |
| **Perplexity (research)** | ❌ **absent** | Topic research brief (`research.py`) | **[new] Never configured. `research_topic()` has returned an empty string on every single pipeline run in production.** Every script has been written with zero external fact-grounding — directly explains why the audit found scripts leaning on vague claims ("mindset shift," "millionaires think differently") rather than specific numbers. |
| **Anthropic (Claude)** | ⚠️ present (`ANTHROPIC_API_KEY`) but **unused** | — | **[new] Dead secret.** `grep -rn "anthropic"` across all `.py` files returns zero matches. `pipeline.py`'s own docstring (line 199) says "Generate script (Claude, value-first...)" but the actual import is `openai` — the system was likely switched from Claude to GPT-4o at some point and the secret/docstring were never cleaned up. **Docs/code mismatch, directly confirmed.** |
| **TikTok** | ❌ absent (all 3 `TIKTOK_ACCESS_TOKEN_*`) | Cross-post | **[new] Never configured. Every TikTok cross-post has silently no-op'd (non-fatal step in `pipeline.py`) for the life of the project.** |
| **Instagram** | ❌ absent (all 3, plus AWS S3 vars) | Cross-post via Reels | **[new] Never configured.** The public landing page (`web/app/page.tsx`) advertises "Instagram — Reels via S3-hosted video delivery" as an active platform. It has never posted anything. |
| Bandwidth apps (`M4B_*`: Honeygain, EarnApp, Pawns, PacketStream, Repocket, TraffMonetizer) | ✅ several present | Separate passive-income side-system (`bandwidth/`), unrelated to video content | Out of scope for this mission — noted for completeness only |

**Implication for V2 design**: the current system's real, funded, working media pipeline is: OpenAI GPT-4o (script) → ElevenLabs or gTTS (voice) → Pexels/Pixabay stock footage (visuals) → YouTube only (single real distribution channel). Two of three advertised distribution platforms and the entire "AI video" and "research" layers have been inert since launch. **The V2 system must be designed around what's actually funded and working today — free/already-paid-for resources as the default, not the aspirational feature set the docs describe.** This directly matches user guidance to maximize the existing free stock-footage strategy rather than assume new paid-API budget.

## 2. Repository architecture map

```
SIDEHUSTLE-ENGINE/
├── youtube/                    # Core pipeline (Python)
│   ├── pipeline.py             # Orchestrator — see step list below
│   ├── generate_script.py      # OpenAI GPT-4o — script/title/description/tags
│   ├── generate_voice.py       # ElevenLabs (primary) → gTTS (free fallback)
│   ├── generate_ai_footage.py  # Kling/PiAPI — NEVER RUNS (no key configured)
│   ├── fetch_footage.py        # Pexels → Pixabay — THE ACTUAL VISUAL PIPELINE
│   ├── generate_video.py       # Assembly (ffmpeg-based, not yet read in this pass)
│   ├── research.py             # Perplexity — NEVER RUNS (no key configured)
│   ├── trending_topics.py      # Google Trends (not yet read in this pass)
│   ├── analytics_loop.py       # Reads analytics_{channel}.json
│   ├── ab_test.py              # BROKEN — view-fetch always returns 0 on failure [confirmed]
│   ├── kv_sync.py              # Pushes pipeline_log entries to Upstash Redis
│   ├── upload_youtube.py / upload_tiktok.py / upload_instagram.py
│   ├── update_videos.py        # One-time cleanup utility, second unused hashtag set [confirmed]
│   ├── get_refresh_token.py / get_token.py  # OAuth token generation (local-only, gitignored output)
│   ├── channels/{finance,tech,luxury}.yaml  # Per-channel config, static seo_tags [confirmed]
│   ├── hooks/{finance,tech,luxury}_hooks.txt  # 50-line static hook pools, no history check [confirmed]
│   └── affiliates/{finance,tech,luxury}_affiliates.yaml
├── dashboard/                  # Discord earnings report (Python)
│   ├── earnings_tracker.py     # Hardcoded 200-views assumption [confirmed]
│   └── report_generator.py
├── web/                        # Vercel Next.js dashboard
│   ├── app/{page,dashboard/page,system/page}.tsx
│   ├── lib/pipeline/{index,kv,schema}.ts   # KV-backed dashboard summary
│   └── components/dashboard/{ChannelCard,MetricsBar,EarningsPanel}.tsx
├── bandwidth/                  # Unrelated passive-income side-system
├── .github/workflows/
│   ├── daily_upload.yml        # Single 10AM EDT cron, 3 parallel jobs, continue-on-error [confirmed]
│   ├── ab_test_check.yml       # Every 6h
│   ├── earnings_report.yml     # Discord report
│   └── (Copilot setup workflow — unrelated to this mission)
├── pipeline_log.jsonl          # Append-only, committed via `git add -f` [confirmed]
├── pending_ab_tests.json       # Append-only, committed via `git add -f`
├── client_secrets.json, youtube/token_{channel}.json  # Placeholder templates on HEAD; real values in git history [confirmed, see Security checklist]
└── config/{settings.yaml, secrets.example.yaml}
```

## 3. State that disappears between GitHub Actions runs

Each of the 3 channel jobs runs on a **fresh `ubuntu-latest` runner** — nothing on disk persists between runs except what's explicitly committed back to the repo. Confirmed ephemeral (lost every run):

- `temp/footage/*.mp4`, `temp/*.mp3`, generated video files — deleted by `_cleanup_temp()` on success, or simply discarded with the runner on failure (no cleanup-on-failure path, matching the prior audit's Finding F).
- Any in-memory footage-selection history — `fetch_footage.py` and `generate_ai_footage.py` have no concept of "what did we use last time," because there's no persisted state to check even if they wanted to.
- `analytics_{channel}.json` — **this one is subtle and important**: it's read and written within a single run (`_inject_winning_keywords` in `ab_test.py`) but is **not** in the `git add -f` list in `daily_upload.yml`'s `commit-logs` job (only `pipeline_log.jsonl` and `pending_ab_tests.json` are). So `analytics_{channel}.json` is being written to the runner's ephemeral filesystem and then **discarded at the end of every single run** — the "60% analytics bias" topic-selection tier in `pipeline.py` almost certainly always sees a missing/empty file and falls through, meaning **the analytics-winner topic tier has likely never actually fired**, independent of the separately-confirmed A/B view-fetch bug. This is a new, more severe version of the prior audit's Item 2c finding. **[new]**

**What does persist** (committed back to the repo by the `commit-logs` job): `pipeline_log.jsonl`, `pending_ab_tests.json`. That's it. This is the entire durable memory of the current system, and it's a flat append-only log, not queryable state — which is exactly why Phase 2 (durable data model) matters.

## 4. Hardcoded/estimated dashboard values [confirmed + extended]

- `dashboard/earnings_tracker.py:108-121` — `avg_views_per_video = 200`, hardcoded, never uses the `analytics_{channel}.json` it loads.
- `web/lib/pipeline/index.ts:60-71` — `views = run.views ?? 200`; `run.views` can never be real (pipeline's KV push never sets it).
- `web/lib/pipeline/index.ts:76` — `targetUploads: 9` (stale 3×/day×3-channel assumption; real cadence has been 1×/day/channel since `28fd210`, 2026-04-08).
- `web/app/page.tsx` `STATS` array — `'9' Daily uploads`, static marketing string, same stale assumption.
- `web/app/system/page.tsx` — describes "analytics feedback loops" and TikTok/Instagram distribution as active capabilities; **[new]** now confirmed false on two independent counts (analytics file doesn't persist across runs at all, and TikTok/Instagram have no credentials, ever).

## 5. Every place errors are silently swallowed [confirmed + extended]

Bare or near-bare `except Exception: pass`/`return default` patterns, confirmed by direct read:
- `ab_test.py:67-75` (`_get_video_views` → returns `0`) — the highest-impact one, already covered in depth by the prior audit.
- `web/lib/pipeline/kv.ts` — all 5 read functions.
- `dashboard/earnings_tracker.py` analytics load (`except Exception: pass`, then proceeds with the hardcoded default anyway).
- `pipeline.py` — steps 8 (AI footage), 8b's inner keyword extraction, 11 (TikTok), 12 (Instagram), 13b (KV sync) are all explicitly `# noqa: BLE001` non-fatal catches, by design, per the pipeline's own step comments — **this one is largely intentional and reasonable** (a TikTok failure shouldn't kill the YouTube upload), the problem is these failures are also never surfaced anywhere durable (only ephemeral `print()` to a GitHub Actions log that gets discarded), so there is no way to distinguish "TikTok cross-post has been failing for 3 months" from "TikTok cross-post succeeded" after the fact. **[new]** This is a truth/observability gap, not just an error-handling gap — see Phase 1.
- `research.py`, `generate_ai_footage.py` — both correctly return empty/`[]` and log to stdout on missing credentials (this is fine, by design), but again nothing durable records "research has been unavailable for 3 months."

## 6. Model/provider mismatches between docs and code [new — not in prior audit]

1. `pipeline.py:199` docstring says "Generate script (Claude, ...)" — code uses OpenAI GPT-4o. `ANTHROPIC_API_KEY` is configured and unused.
2. `web/app/page.tsx` markets Instagram as "Reels via S3-hosted video delivery" and TikTok as "Auto-upload with A/B title testing" (actually A/B testing is YouTube-only, per `ab_test.py`) — neither platform has ever posted.
3. `web/app/system/page.tsx` describes a working "analytics feedback loop" — the underlying file doesn't survive a single GitHub Actions run, on top of the already-confirmed always-zero view-fetch.
4. `youtube/update_videos.py` contains a second, different static hashtag set (`HASHTAGS_BY_CHANNEL`) that doesn't match what's actually published — confirms this utility was never run live in its current form (prior audit Finding G, re-confirmed).

## 7. Deployment surface
- **GitHub Actions**: 3 workflows confirmed (`daily_upload.yml`, `ab_test_check.yml`, `earnings_report.yml`), plus an unrelated Copilot-setup workflow. All secrets enumerated in Section 1.
- **Vercel**: project `sidehustle-engine` (`prj_HwCWqvReqR2NJiKzodCFIDR1LXEk` per user-supplied context) — Next.js app in `web/`, backed by Upstash Redis via `@upstash/redis`. Live inspection via `vercel` CLI wasn't available in this session (not installed, no MCP auth); everything above was derived from reading the actual dashboard source, which is authoritative for behavior regardless.
- **Storage**: no database beyond Upstash KV (key-value only, no query capability) and the two committed JSONL/JSON log files. No object storage in active use (S3 vars are unset).

## 8. What this means for V2's starting posture

1. **Default to what's actually funded**: OpenAI (script), ElevenLabs-or-gTTS (voice), Pexels/Pixabay (visuals), YouTube (distribution). Treat Kling, Perplexity, TikTok, and Instagram as optional, feature-flagged, off-by-default additions — not as capabilities to assume or restore by default. See [VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md) and [COST_MODEL.md](COST_MODEL.md).
2. **The analytics-persistence gap is now a Phase 1 priority alongside the already-known A/B view-fetch bug** — even if the view-fetch bug is fixed, the winning-topic signal still has nowhere durable to live under the current file-based approach. This directly motivates Phase 2's durable data model.
3. **Distribution is YouTube-only in practice today.** V2 should either genuinely fund and fix TikTok/Instagram or stop claiming them in user-facing copy — "Never represent estimated, placeholder, stale, or unavailable data as live" applies to marketing copy, not just dashboard numbers.
