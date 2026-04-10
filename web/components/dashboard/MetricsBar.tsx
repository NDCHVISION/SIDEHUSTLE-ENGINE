'use client';

import { motion } from 'framer-motion';

interface MetricsBarProps {
  todayUploads:   number;
  targetUploads:  number;
  pendingABTests: number;
}

export default function MetricsBar({ todayUploads, targetUploads, pendingABTests }: MetricsBarProps) {
  const pct      = Math.min((todayUploads / targetUploads) * 100, 100);
  const complete = todayUploads >= targetUploads;

  return (
    <div className="bg-brand-smoke border border-brand-ash p-6 flex flex-col sm:flex-row gap-6 sm:items-center sm:justify-between">

      {/* Upload progress */}
      <div className="flex-1 space-y-3">
        <div className="flex items-baseline justify-between">
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40">
            Today&apos;s uploads
          </p>
          <span className={`font-mono text-sm ${complete ? 'text-brand-gold' : 'text-brand-white/60'}`}>
            <span className="font-display text-2xl">{todayUploads}</span>
            <span className="text-brand-white/30"> / {targetUploads}</span>
          </span>
        </div>

        <div className="h-px bg-brand-ash overflow-hidden">
          <motion.div
            className={`h-full ${complete ? 'bg-brand-gold' : 'bg-brand-gold/50'}`}
            initial={{ width: 0 }}
            animate={{ width: `${pct}%` }}
            transition={{ duration: 1, ease: [0.16, 1, 0.3, 1], delay: 0.2 }}
          />
        </div>

        <div className="flex gap-1">
          {Array.from({ length: targetUploads }).map((_, i) => (
            <div
              key={i}
              className={`h-1 flex-1 rounded-full transition-colors duration-500 ${
                i < todayUploads ? 'bg-brand-gold' : 'bg-brand-ash'
              }`}
            />
          ))}
        </div>
      </div>

      <div className="hidden sm:block w-px h-12 bg-brand-ash" />
      <div className="sm:hidden h-px bg-brand-ash" />

      {/* Pending A/B tests */}
      <div className="flex sm:flex-col items-center sm:items-end gap-3 sm:gap-1">
        <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40">Pending A/B</p>
        <div className="flex items-baseline gap-1.5">
          <span className={`font-display text-4xl leading-none ${
            pendingABTests > 0 ? 'text-brand-gold' : 'text-brand-white/20'
          }`}>
            {pendingABTests}
          </span>
          <span className="font-mono text-[10px] text-brand-white/30 uppercase tracking-widest">
            test{pendingABTests !== 1 ? 's' : ''}
          </span>
        </div>
      </div>

    </div>
  );
}
