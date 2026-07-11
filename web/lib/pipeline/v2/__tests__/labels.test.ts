import { describe, expect, it } from 'vitest';
import {
  completenessTone,
  containsPlaceholder,
  describeState,
  formatMetric,
  isTrustworthy,
} from '../labels';
import type { LabeledMetric } from '../schema';

describe('describeState', () => {
  it('labels live as positive', () => {
    expect(describeState('live').tone).toBe('positive');
  });

  it('labels placeholder as critical', () => {
    expect(describeState('placeholder').tone).toBe('critical');
  });

  it('labels estimated as warning, never positive', () => {
    // Direct check against "do not show simulated revenue unless
    // explicitly labeled as a scenario model" — estimated must never read
    // as trustworthy as a live number.
    expect(describeState('estimated').tone).not.toBe('positive');
  });
});

describe('formatMetric', () => {
  it('renders a live value bare, no extra label clutter', () => {
    const metric: LabeledMetric = { value: 1125, state: 'live' };
    expect(formatMetric(metric)).toBe('1125');
  });

  it('renders measured_zero bare too — a real zero looks like a normal number', () => {
    const metric: LabeledMetric = { value: 0, state: 'measured_zero' };
    expect(formatMetric(metric)).toBe('0');
  });

  it('never silently renders an estimated number as if it were live', () => {
    const metric: LabeledMetric = { value: 200, state: 'estimated' };
    const rendered = formatMetric(metric);
    expect(rendered).toContain('estimated');
  });

  it('never silently renders a placeholder as if it were live', () => {
    const metric: LabeledMetric = { value: 200, state: 'placeholder' };
    expect(formatMetric(metric)).toContain('placeholder');
  });

  it('renders unavailable with no number at all, not a null-coerced zero', () => {
    const metric: LabeledMetric = { value: null, state: 'unavailable' };
    const rendered = formatMetric(metric);
    expect(rendered).not.toContain('0');
    expect(rendered.toLowerCase()).toContain('unavailable');
  });

  it('respects the decimals option', () => {
    const metric: LabeledMetric = { value: 3.14159, state: 'live' };
    expect(formatMetric(metric, { decimals: 2 })).toBe('3.14');
  });

  it(
    'regression: this is the exact fix for web/lib/pipeline/index.ts `run.views ?? 200` ' +
      '— an unavailable metric must never format as the bare number 200',
    () => {
      const metric: LabeledMetric = { value: null, state: 'unavailable' };
      expect(formatMetric(metric)).not.toBe('200');
    },
  );
});

describe('isTrustworthy', () => {
  it('is true for live and measured_zero', () => {
    expect(isTrustworthy('live')).toBe(true);
    expect(isTrustworthy('measured_zero')).toBe(true);
  });

  it('is false for every other state', () => {
    for (const state of ['unavailable', 'api_error', 'unauthorized', 'stale', 'estimated', 'placeholder'] as const) {
      expect(isTrustworthy(state)).toBe(false);
    }
  });
});

describe('containsPlaceholder', () => {
  it('detects a placeholder buried among real metrics', () => {
    const metrics: LabeledMetric[] = [
      { value: 5, state: 'live' },
      { value: 200, state: 'placeholder' },
      { value: 0, state: 'measured_zero' },
    ];
    expect(containsPlaceholder(metrics)).toBe(true);
  });

  it('returns false when there are no placeholders', () => {
    const metrics: LabeledMetric[] = [
      { value: 5, state: 'live' },
      { value: null, state: 'unavailable' },
    ];
    expect(containsPlaceholder(metrics)).toBe(false);
  });
});

describe('completenessTone', () => {
  it('is positive at or above 95%', () => {
    expect(completenessTone(95)).toBe('positive');
    expect(completenessTone(100)).toBe('positive');
  });

  it('is warning between 70% and 95%', () => {
    expect(completenessTone(80)).toBe('warning');
  });

  it('is critical below 70%', () => {
    expect(completenessTone(50)).toBe('critical');
  });
});
