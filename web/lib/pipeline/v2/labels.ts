/**
 * web/lib/pipeline/v2/labels.ts
 * Pure display-logic helpers for rendering a LabeledMetric honestly.
 * Kept separate from React components so it's trivially unit-testable.
 */

import type { DataState, LabeledMetric } from './schema';

export interface StateDisplay {
  label: string;
  tone: 'positive' | 'neutral' | 'warning' | 'critical';
}

const STATE_DISPLAY: Record<DataState, StateDisplay> = {
  live: { label: 'Live', tone: 'positive' },
  measured_zero: { label: 'Live (zero)', tone: 'neutral' },
  unavailable: { label: 'Unavailable', tone: 'neutral' },
  api_error: { label: 'API error', tone: 'critical' },
  unauthorized: { label: 'Credential error', tone: 'critical' },
  stale: { label: 'Stale', tone: 'warning' },
  estimated: { label: 'Estimated', tone: 'warning' },
  placeholder: { label: 'Placeholder', tone: 'critical' },
};

export function describeState(state: DataState): StateDisplay {
  return STATE_DISPLAY[state];
}

/**
 * The single formatting function every dashboard number must pass through.
 * This is the direct structural fix for `run.views ?? 200` and
 * `avg_views_per_video = 200` — there is no code path here that lets a
 * placeholder/estimated number render without its label, because the
 * label is part of the return value, not an afterthought.
 */
export function formatMetric(metric: LabeledMetric, opts?: { decimals?: number }): string {
  const decimals = opts?.decimals ?? 0;
  const display = describeState(metric.state);

  if (metric.value === null) {
    return display.label;
  }
  const formattedValue = metric.value.toFixed(decimals);
  if (metric.state === 'live' || metric.state === 'measured_zero') {
    return formattedValue;
  }
  return `${formattedValue} (${display.label.toLowerCase()})`;
}

/** True only for states that represent a genuinely fresh, trustworthy read. */
export function isTrustworthy(state: DataState): boolean {
  return state === 'live' || state === 'measured_zero';
}

/**
 * Placeholder values must NEVER appear outside dev/test. A dashboard that
 * renders a placeholder in what looks like a production view is exactly
 * the failure mode this whole schema exists to prevent — surfacing it here
 * lets a page-level check assert zero placeholders are ever shown to a
 * real viewer.
 */
export function containsPlaceholder(metrics: LabeledMetric[]): boolean {
  return metrics.some((m) => m.state === 'placeholder');
}

export function completenessTone(pct: number): StateDisplay['tone'] {
  if (pct >= 95) return 'positive';
  if (pct >= 70) return 'warning';
  return 'critical';
}
