'use client';

import { motion } from 'framer-motion';
import type { EarningsSnapshot } from '@/lib/pipeline';

interface EstimatedRevenue {
  finance: number;
  tech:    number;
  luxury:  number;
  total:   number;
}

interface EarningsPanelProps {
  earnings:         EarningsSnapshot | null;
  estimatedRevenue: EstimatedRevenue | null;
}

function fmt(n: number) {
  return n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export default function EarningsPanel({ earnings, estimatedRevenue }: EarningsPanelProps) {
  const bandwidthTotal = earnings?.total_usd ?? 0;
  const youtubeTotal   = estimatedRevenue?.total ?? 0;
  const grandTotal     = bandwidthTotal + youtubeTotal;

  return (
    <div className="bg-brand-smoke border border-brand-ash p-6 space-y-6">

      {/* Grand total */}
      <div className="flex items-baseline justify-between">
        <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40">Revenue</p>
        <motion.span
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.6, delay: 0.3 }}
          className="font-display text-4xl text-brand-gold leading-none"
        >
          ${fmt(grandTotal)}
        </motion.span>
      </div>

      {/* YouTube per channel */}
      {estimatedRevenue && (
        <div className="space-y-2 border-t border-brand-ash pt-4">
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/30 mb-3">
            YouTube est. (30d)
          </p>
          {(
            [
              { label: 'Finance', value: estimatedRevenue.finance, rpm: 30 },
              { label: 'Tech',    value: estimatedRevenue.tech,    rpm: 20 },
              { label: 'Luxury',  value: estimatedRevenue.luxury,  rpm: 10 },
            ] as const
          ).map(({ label, value, rpm }) => (
            <div key={label} className="flex items-center gap-3">
              <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/40 w-16 shrink-0">
                {label}
              </span>
              <div className="flex-1 h-px bg-brand-ash relative overflow-visible">
                <motion.div
                  className="absolute top-0 left-0 h-full bg-brand-gold/60"
                  initial={{ width: 0 }}
                  animate={{ width: `${Math.min((value / Math.max(estimatedRevenue.total, 1)) * 100, 100)}%` }}
                  transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1], delay: 0.4 }}
                />
              </div>
              <span className="font-mono text-[11px] text-brand-white/60 w-14 text-right shrink-0">
                ${fmt(value)}
              </span>
              <span className="font-mono text-[9px] text-brand-white/25 w-12 shrink-0">
                RPM {rpm}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Bandwidth apps */}
      <div className="space-y-2 border-t border-brand-ash pt-4">
        <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/30 mb-3">
          Bandwidth apps
        </p>
        {earnings ? (
          <>
            {earnings.results
              .filter(r => r.status !== 'skipped')
              .map(r => (
                <div key={r.app} className="flex items-center justify-between">
                  <span className="font-mono text-[11px] text-brand-white/50">{r.app}</span>
                  <span className={`font-mono text-[11px] ${
                    r.status === 'error'
                      ? 'text-brand-crimson'
                      : r.balance != null
                        ? 'text-brand-white/70'
                        : 'text-brand-white/20'
                  }`}>
                    {r.status === 'error' ? 'Error' : r.balance != null ? `$${fmt(r.balance)}` : '—'}
                  </span>
                </div>
              ))}
            <div className="flex items-center justify-between pt-1 border-t border-brand-ash/60">
              <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/30">Total</span>
              <span className="font-mono text-sm text-brand-gold">${fmt(bandwidthTotal)}</span>
            </div>
            {earnings.timestamp && (
              <p className="font-mono text-[9px] text-brand-white/20 text-right">
                Updated {new Date(earnings.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </p>
            )}
          </>
        ) : (
          <p className="font-mono text-[11px] text-brand-white/20">No data yet</p>
        )}
      </div>

    </div>
  );
}
