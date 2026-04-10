import type { Metadata } from 'next';
import Nav from '@/components/Nav';

export const metadata: Metadata = {
  title: 'System Architecture — NDCH-SH',
  description: 'How the NDCH Sidehustle Engine automates content generation and multi-platform publishing.',
};

const PIPELINE_STEPS = [
  {
    step: '01',
    title: 'Topic Selection',
    desc:  'Three-tier selection: 60% analytics winners, 25% trending (Google Trends), 15% seed topics. Always data-driven.',
  },
  {
    step: '02',
    title: 'Script Generation',
    desc:  'Claude AI generates a structured script optimized for the channel niche — Finance, Tech, or Luxury.',
  },
  {
    step: '03',
    title: 'A/B Title Testing',
    desc:  'Two title variants are generated per video. The winner is selected after 24h based on YouTube analytics.',
  },
  {
    step: '04',
    title: 'Video Production',
    desc:  'Automated video assembly with voiceover, visuals, and branding applied per channel identity.',
  },
  {
    step: '05',
    title: 'Multi-Platform Publish',
    desc:  'YouTube upload → TikTok cross-post → Instagram Reels via S3 pre-signed URL delivery.',
  },
  {
    step: '06',
    title: 'Analytics Feedback',
    desc:  'Post-publish view data feeds back into topic selection — winning topics rise, poor performers drop.',
  },
];

const CHANNELS = [
  {
    name:  'Finance',
    rpm:   '$30',
    desc:  'Personal finance, investing, wealth-building content targeting high-CPM advertisers.',
  },
  {
    name:  'Tech',
    rpm:   '$20',
    desc:  'Software, gadgets, and productivity content targeting mid-range advertiser spend.',
  },
  {
    name:  'Luxury',
    rpm:   '$10',
    desc:  'Aspirational lifestyle and luxury goods content with broad demographic appeal.',
  },
];

const INFRASTRUCTURE = [
  { label: 'Orchestration',  value: 'GitHub Actions (parallel matrix)' },
  { label: 'AI / Script',    value: 'Claude (Anthropic API)'            },
  { label: 'Video hosting',  value: 'AWS S3 + pre-signed URLs'          },
  { label: 'Live data',      value: 'Upstash Redis (KV)'                },
  { label: 'Frontend',       value: 'Next.js 16 + Vercel ISR'           },
  { label: 'Earnings',       value: 'Bandwidth app API polling'         },
];

export default function SystemPage() {
  return (
    <>
      <Nav />

      <main className="px-6 md:px-14 lg:px-20 py-20 max-w-[1400px] mx-auto space-y-24">

        {/* ── Header ────────────────────────────────────────── */}
        <div className="max-w-2xl">
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-gold/60 mb-4">
            Architecture
          </p>
          <h1 className="font-display text-[clamp(2.5rem,6vw,5.5rem)] text-brand-white uppercase leading-none tracking-wide mb-6">
            How It<br />Works
          </h1>
          <p className="text-brand-white/50 text-base leading-relaxed">
            Six automated steps run daily across three niches — no manual intervention required.
            The pipeline self-improves over time through analytics feedback loops.
          </p>
        </div>

        {/* ── Pipeline steps ────────────────────────────────── */}
        <section>
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-8">
            Pipeline
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {PIPELINE_STEPS.map(({ step, title, desc }) => (
              <div key={step} className="border border-brand-ash bg-brand-smoke p-6 flex flex-col gap-4">
                <span className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-gold/50">
                  Step {step}
                </span>
                <h3 className="font-display text-2xl text-brand-white uppercase tracking-wide leading-none">
                  {title}
                </h3>
                <p className="font-mono text-[11px] text-brand-white/40 leading-relaxed">
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* ── Channels ──────────────────────────────────────── */}
        <section>
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-8">
            Channels
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {CHANNELS.map(({ name, rpm, desc }) => (
              <div key={name} className="border border-brand-ash bg-brand-smoke p-6 flex flex-col gap-3">
                <div className="flex items-baseline justify-between gap-3">
                  <h3 className="font-display text-3xl text-brand-white uppercase tracking-wide leading-none">
                    {name}
                  </h3>
                  <span className="font-mono text-sm text-brand-gold">{rpm} RPM</span>
                </div>
                <p className="font-mono text-[11px] text-brand-white/40 leading-relaxed">
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* ── Infrastructure ────────────────────────────────── */}
        <section>
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-8">
            Infrastructure
          </p>
          <div className="border border-brand-ash bg-brand-smoke divide-y divide-brand-ash max-w-2xl">
            {INFRASTRUCTURE.map(({ label, value }) => (
              <div key={label} className="flex items-center justify-between px-6 py-4 gap-4">
                <span className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40 shrink-0">
                  {label}
                </span>
                <span className="font-mono text-[11px] text-brand-white/70 text-right">
                  {value}
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* ── Footer CTA ────────────────────────────────────── */}
        <section className="border-t border-brand-ash pt-16 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-6">
          <div>
            <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-2">Live ops</p>
            <h2 className="font-display text-[clamp(1.8rem,4vw,3rem)] text-brand-white uppercase leading-none">
              Check the dashboard
            </h2>
          </div>
          <a
            href="/dashboard"
            className="font-mono text-[11px] tracking-[0.3em] uppercase bg-brand-gold text-brand-offBlack px-6 py-3 hover:bg-brand-gold/90 transition-colors duration-200 self-start sm:self-auto whitespace-nowrap"
          >
            Open Dashboard →
          </a>
        </section>

      </main>
    </>
  );
}
