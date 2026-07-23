'use client';

import { motion } from 'framer-motion';
import { formatMetric, describeState } from '@/lib/pipeline/v2/labels';
import type { VisualHealth, LabeledMetric } from '@/lib/pipeline/v2/schema';

const TONE_CLASS: Record<string, string> = {
  positive: 'text-brand-gold',
  neutral: 'text-brand-white/50',
  warning: 'text-amber-400',
  critical: 'text-brand-crimson',
};

const CHANNEL_LABEL: Record<string, string> = {
  finance: 'Finance',
  tech: 'Tech',
  luxury: 'Luxury',
};

function MetricRow({
  label,
  metric,
  decimals = 0,
  suffix = '',
}: {
  label: string;
  metric: LabeledMetric;
  decimals?: number;
  suffix?: string;
}) {
  const display = describeState(metric.state);
  const formatted = formatMetric(metric, { decimals });

  return (
    <div className="flex justify-between items-baseline gap-4 py-2 border-b border-brand-ash/60 last:border-b-0">
      <span className="font-mono text-[10px] tracking-[0.2em] uppercase text-brand-white/40">{label}</span>
      <span className={`font-mono text-sm tabular-nums ${TONE_CLASS[display.tone]}`}>
        {formatted}
        {metric.state === 'live' || metric.state === 'measured_zero' ? suffix : ''}
      </span>
    </div>
  );
}

/**
 * Visual Health section — docs/v2/DASHBOARD_SPEC.md.
 *
 * Every number here is a LabeledMetric: it renders with its DataState
 * baked into the same value the tone color reads from, so there is no
 * code path where an ESTIMATED or PLACEHOLDER number can render with the
 * same visual weight as a LIVE one. This is the direct structural fix for
 * the confirmed `run.views ?? 200` / `avg_views_per_video = 200` pattern
 * in the current dashboard (docs/v2/CURRENT_SYSTEM_MAP.md section 4).
 */
export default function VisualHealthPanel({ health }: { health: VisualHealth }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
      className="bg-brand-smoke border border-brand-ash p-6 flex flex-col gap-4"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/40 mb-1">Visual Health</p>
          <h3 className="font-display text-2xl text-brand-white tracking-wide uppercase leading-none">
            {CHANNEL_LABEL[health.channel]}
          </h3>
        </div>
        <span className="font-mono text-[9px] text-brand-white/20">
          updated {new Date(health.updatedAt).toLocaleString()}
        </span>
      </div>

      <div className="flex flex-col">
        <MetricRow label="AI generation success" metric={health.aiGenerationSuccessRate} decimals={0} suffix="%" />
        <MetricRow label="Stock fallback rate" metric={health.stockFallbackRate} decimals={0} suffix="%" />
        <MetricRow label="Screen recording usage" metric={health.screenRecordingUsageRate} decimals={0} suffix="%" />
        <MetricRow label="Exact duplicate rate" metric={health.exactDuplicateRate} decimals={1} suffix="%" />
        <MetricRow label="Near-duplicate rate" metric={health.nearDuplicateRate} decimals={1} suffix="%" />
        <MetricRow label="Archetype fatigue" metric={health.archetypeFatigueScore} decimals={1} />
        <MetricRow label="First-frame similarity" metric={health.firstFrameSimilarityScore} decimals={2} />
        <MetricRow label="Mean semantic relevance" metric={health.meanSemanticRelevanceScore} decimals={1} />
        <MetricRow label="Mean visual novelty" metric={health.meanVisualNoveltyScore} decimals={1} />
        <MetricRow label="Assets in cooldown" metric={health.assetsInCooldown} decimals={0} />
        <MetricRow label="Quality-gate rejections" metric={health.qualityGateRejectionCount} decimals={0} />
      </div>
    </motion.div>
  );
}
