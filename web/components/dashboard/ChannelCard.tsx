'use client';

import { motion } from 'framer-motion';
import type { ChannelStatus, PipelineRun } from '@/lib/pipeline';

function formatAge(hoursAgo: number | null): string {
  if (hoursAgo === null) return '—';
  if (hoursAgo < 1)     return 'just now';
  if (hoursAgo < 24)    return `${Math.floor(hoursAgo)}h ago`;
  return `${Math.floor(hoursAgo / 24)}d ago`;
}

function platformBadges(run: PipelineRun) {
  return [
    { label: 'YT', ok: !!run.youtube_video_id },
    { label: 'TT', ok: run.tiktok_ok    ?? false },
    { label: 'IG', ok: run.instagram_ok ?? false },
  ];
}

const HEALTH_CONFIG = {
  healthy: { dot: 'bg-brand-gold',        ring: 'ring-brand-gold/30',    label: 'Healthy',  pulse: true  },
  stale:   { dot: 'bg-amber-400',         ring: 'ring-amber-400/30',     label: 'Stale',    pulse: false },
  failing: { dot: 'bg-brand-crimson',     ring: 'ring-brand-crimson/30', label: 'Failing',  pulse: true  },
  unknown: { dot: 'bg-brand-white/20',    ring: 'ring-white/10',         label: 'No data',  pulse: false },
} as const;

const CHANNEL_LABEL: Record<string, string> = {
  finance: 'Finance',
  tech:    'Tech',
  luxury:  'Luxury',
};

export default function ChannelCard({ status }: { status: ChannelStatus }) {
  const { channel, lastRun, health, hoursAgo } = status;
  const cfg = HEALTH_CONFIG[health];

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
      className="bg-brand-smoke border border-brand-ash p-6 flex flex-col gap-5"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40 mb-1">Channel</p>
          <h3 className="font-display text-3xl text-brand-white tracking-wide uppercase leading-none">
            {CHANNEL_LABEL[channel]}
          </h3>
        </div>
        <div className="flex items-center gap-2 mt-1">
          <div className={`relative flex items-center justify-center w-7 h-7 rounded-full ring-2 ${cfg.ring}`}>
            <span className={`block w-2.5 h-2.5 rounded-full ${cfg.dot}`} />
            {cfg.pulse && (
              <span className={`absolute inset-0 rounded-full ${cfg.dot} opacity-30 animate-ping`} />
            )}
          </div>
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/50">
            {cfg.label}
          </span>
        </div>
      </div>

      {/* Last run */}
      <div className="space-y-2 border-t border-brand-ash pt-4">
        <div className="flex justify-between items-baseline">
          <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/40">Last run</span>
          <span className={`font-mono text-sm ${
            health === 'failing' ? 'text-brand-crimson' :
            health === 'stale'   ? 'text-amber-400'     :
            health === 'healthy' ? 'text-brand-gold'    :
                                   'text-brand-white/30'
          }`}>
            {formatAge(hoursAgo)}
          </span>
        </div>

        {lastRun?.topic && (
          <div className="flex justify-between items-baseline gap-4">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/40 shrink-0">Topic</span>
            <span className="font-mono text-[11px] text-brand-white/60 text-right truncate">{lastRun.topic}</span>
          </div>
        )}

        {lastRun?.title_a && (
          <div className="flex justify-between items-baseline gap-4">
            <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/40 shrink-0">Title</span>
            <span className="font-mono text-[11px] text-brand-white/60 text-right truncate">
              {lastRun.title_used === 'b' ? lastRun.title_b : lastRun.title_a}
            </span>
          </div>
        )}
      </div>

      {/* Platform badges */}
      {lastRun && (
        <div className="flex gap-2 pt-1">
          {platformBadges(lastRun).map(({ label, ok }) => (
            <span
              key={label}
              className={`font-mono text-[9px] tracking-[0.2em] px-2 py-1 border ${
                ok
                  ? 'border-brand-gold/40 text-brand-gold bg-brand-gold/5'
                  : 'border-brand-white/10 text-brand-white/20'
              }`}
            >
              {label}
            </span>
          ))}
        </div>
      )}

      {/* YouTube link */}
      {lastRun?.youtube_video_id && (
        <a
          href={`https://youtu.be/${lastRun.youtube_video_id}`}
          target="_blank"
          rel="noopener noreferrer"
          className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/30 hover:text-brand-gold transition-colors duration-300"
        >
          View on YouTube →
        </a>
      )}
    </motion.div>
  );
}
