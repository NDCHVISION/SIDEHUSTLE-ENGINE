'use client';

import { motion } from 'framer-motion';
import Link from 'next/link';
import Nav from '@/components/Nav';
import { fadeUpContainer, fadeUpItem } from '@/lib/motion-variants';

const PLATFORMS = [
  { label: 'YouTube',   desc: 'Auto-upload with A/B title testing'         },
  { label: 'TikTok',    desc: 'Cross-post after YouTube publish'            },
  { label: 'Instagram', desc: 'Reels via S3-hosted video delivery'          },
];

const STATS = [
  { value: '3',   label: 'Channels'      },
  { value: '9',   label: 'Daily uploads' },
  { value: '24h', label: 'A/B eval cycle' },
  { value: 'KV',  label: 'Live data sync' },
];

export default function HomePage() {
  return (
    <>
      <Nav />

      <main className="flex flex-col">

        {/* ── Hero ──────────────────────────────────────────── */}
        <section className="relative min-h-screen flex flex-col items-center justify-center px-6 md:px-14 lg:px-20 py-24 text-center overflow-hidden">

          <div
            aria-hidden="true"
            className="absolute inset-0 pointer-events-none"
            style={{
              background:
                'radial-gradient(ellipse 70% 50% at 50% 0%, rgba(139,0,0,0.18) 0%, transparent 70%)',
            }}
          />

          <motion.div
            aria-hidden="true"
            initial={{ scaleY: 0 }}
            animate={{ scaleY: 1 }}
            transition={{ duration: 1.1, ease: [0.16, 1, 0.3, 1] as const, delay: 0.1 }}
            style={{ transformOrigin: 'top' }}
            className="absolute left-6 md:left-14 lg:left-20 top-0 bottom-0 w-px bg-brand-gold/20"
          />

          <motion.div
            variants={fadeUpContainer}
            initial="hidden"
            animate="show"
            className="relative z-10 max-w-[1000px] w-full flex flex-col items-center"
          >
            <motion.p variants={fadeUpItem} className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-gold/60 mb-6">
              NDCH Sidehustle Engine — v1.0
            </motion.p>

            <motion.h1
              variants={fadeUpItem}
              className="font-display text-[clamp(3.5rem,10vw,9rem)] text-brand-white uppercase leading-none tracking-wide"
            >
              Automated<br />
              <span className="text-brand-gold">Media</span><br />
              Machine
            </motion.h1>

            <motion.p
              variants={fadeUpItem}
              className="mt-8 text-brand-white/50 text-base max-w-lg leading-relaxed"
            >
              Structured content generation, AI-driven topic selection, and
              platform-aligned publishing across YouTube, TikTok, and Instagram —
              fully automated, daily.
            </motion.p>

            <motion.div variants={fadeUpItem} className="flex flex-wrap justify-center gap-4 mt-12">
              <Link
                href="/dashboard"
                className="font-mono text-[11px] tracking-[0.3em] uppercase bg-brand-gold text-brand-offBlack px-6 py-3 hover:bg-brand-gold/90 transition-colors duration-200"
              >
                Live Dashboard →
              </Link>
              <Link
                href="/system"
                className="font-mono text-[11px] tracking-[0.3em] uppercase border border-brand-white/20 text-brand-white/60 hover:text-brand-white hover:border-brand-white/50 px-6 py-3 transition-colors duration-200"
              >
                How It Works
              </Link>
            </motion.div>

            <motion.div variants={fadeUpItem} className="flex flex-wrap justify-center gap-2 mt-10">
              {['Parallel CI', 'Live A/B Testing', 'Multi-Platform', 'v1.0'].map(badge => (
                <span
                  key={badge}
                  className="font-mono text-[10px] tracking-[0.2em] uppercase border border-brand-white/10 bg-brand-smoke px-3 py-1.5 text-brand-white/40"
                >
                  {badge}
                </span>
              ))}
            </motion.div>
          </motion.div>

          {/* Scroll cue */}
          <motion.div
            aria-hidden="true"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 1.6, duration: 0.8 }}
            className="absolute bottom-10 left-1/2 -translate-x-1/2 flex flex-col items-center gap-1"
          >
            <motion.div
              animate={{ y: [0, 6, 0] }}
              transition={{ repeat: Infinity, duration: 1.6, ease: 'easeInOut' }}
              className="w-px h-8 bg-gradient-to-b from-brand-white/20 to-transparent"
            />
            <motion.svg
              animate={{ y: [0, 4, 0] }}
              transition={{ repeat: Infinity, duration: 1.6, ease: 'easeInOut', delay: 0.1 }}
              viewBox="0 0 10 6" fill="none"
              className="w-2.5 h-auto text-brand-white/20"
              aria-hidden="true"
            >
              <path d="M1 1L5 5L9 1" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
            </motion.svg>
          </motion.div>
        </section>

        {/* ── Stats strip ───────────────────────────────────── */}
        <section className="border-y border-brand-ash bg-brand-smoke px-6 md:px-14 lg:px-20 py-10">
          <div className="max-w-[1400px] mx-auto grid grid-cols-2 sm:grid-cols-4 gap-8">
            {STATS.map(({ value, label }) => (
              <div key={label} className="flex flex-col items-center gap-1">
                <span className="font-display text-[clamp(2rem,5vw,3.5rem)] text-brand-gold leading-none">
                  {value}
                </span>
                <span className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/30">
                  {label}
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* ── Platform grid ─────────────────────────────────── */}
        <section className="px-6 md:px-14 lg:px-20 py-24 max-w-[1400px] mx-auto w-full">
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-10">
            Distribution Platforms
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {PLATFORMS.map(({ label, desc }) => (
              <div
                key={label}
                className="border border-brand-ash bg-brand-smoke p-8 flex flex-col gap-4"
              >
                <h3 className="font-display text-3xl text-brand-white uppercase tracking-wide">
                  {label}
                </h3>
                <p className="font-mono text-[11px] text-brand-white/40 leading-relaxed">
                  {desc}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* ── CTA footer block ──────────────────────────────── */}
        <section className="border-t border-brand-ash px-6 md:px-14 lg:px-20 py-24 text-center">
          <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-6">
            Operations
          </p>
          <h2 className="font-display text-[clamp(2.5rem,6vw,5rem)] text-brand-white uppercase leading-none mb-8">
            See it live
          </h2>
          <Link
            href="/dashboard"
            className="inline-block font-mono text-[11px] tracking-[0.3em] uppercase bg-brand-gold text-brand-offBlack px-8 py-4 hover:bg-brand-gold/90 transition-colors duration-200"
          >
            Open Dashboard →
          </Link>
        </section>

      </main>
    </>
  );
}
