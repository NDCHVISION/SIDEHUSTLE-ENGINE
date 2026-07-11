import { describe, expect, it } from 'vitest';
import { DATA_STATE_VALUES, DataStateSchema, LabeledMetricSchema, VisualHealthSchema } from '../schema';

// The Python source of truth: youtube/v2/schema.py's DataState enum.
// Kept as a literal list here (not imported — cross-language) so this test
// fails loudly if either side drifts without the other being updated.
const PYTHON_DATA_STATE_VALUES = [
  'live',
  'measured_zero',
  'unavailable',
  'api_error',
  'unauthorized',
  'stale',
  'estimated',
  'placeholder',
];

describe('DataState parity with youtube/v2/schema.py', () => {
  it('matches the Python DataState enum exactly, same order', () => {
    expect(DATA_STATE_VALUES).toEqual(PYTHON_DATA_STATE_VALUES);
  });

  it('parses every valid state', () => {
    for (const value of DATA_STATE_VALUES) {
      expect(DataStateSchema.parse(value)).toBe(value);
    }
  });

  it('rejects an invalid state', () => {
    expect(() => DataStateSchema.parse('made_up_state')).toThrow();
  });
});

describe('LabeledMetricSchema', () => {
  it('accepts a live metric with a value', () => {
    const result = LabeledMetricSchema.parse({ value: 42, state: 'live' });
    expect(result.value).toBe(42);
  });

  it('accepts an unavailable metric with a null value', () => {
    const result = LabeledMetricSchema.parse({ value: null, state: 'unavailable' });
    expect(result.value).toBeNull();
  });

  it('rejects a metric with a non-numeric value', () => {
    expect(() => LabeledMetricSchema.parse({ value: '42', state: 'live' })).toThrow();
  });
});

describe('VisualHealthSchema', () => {
  it('parses a fully-populated Visual Health record', () => {
    const labeled = { value: 0.9, state: 'live' as const };
    const record = VisualHealthSchema.parse({
      channel: 'luxury',
      aiGenerationSuccessRate: { value: null, state: 'unavailable' },
      stockFallbackRate: labeled,
      screenRecordingUsageRate: { value: 0, state: 'measured_zero' },
      exactDuplicateRate: { value: 0.02, state: 'live' },
      nearDuplicateRate: { value: 0.05, state: 'live' },
      archetypeFatigueScore: { value: 3.2, state: 'live' },
      firstFrameSimilarityScore: { value: 0.4, state: 'live' },
      meanSemanticRelevanceScore: { value: 7.1, state: 'live' },
      meanVisualNoveltyScore: { value: 6.8, state: 'live' },
      assetsInCooldown: { value: 12, state: 'live' },
      qualityGateRejectionCount: { value: 3, state: 'live' },
      updatedAt: new Date().toISOString(),
    });
    expect(record.channel).toBe('luxury');
  });

  it('rejects an invalid channel', () => {
    expect(() =>
      VisualHealthSchema.parse({
        channel: 'nvs_series',
        aiGenerationSuccessRate: { value: null, state: 'unavailable' },
        stockFallbackRate: { value: 1, state: 'live' },
        screenRecordingUsageRate: { value: 0, state: 'measured_zero' },
        exactDuplicateRate: { value: 0, state: 'measured_zero' },
        nearDuplicateRate: { value: 0, state: 'measured_zero' },
        archetypeFatigueScore: { value: 0, state: 'measured_zero' },
        firstFrameSimilarityScore: { value: 0, state: 'measured_zero' },
        meanSemanticRelevanceScore: { value: 0, state: 'measured_zero' },
        meanVisualNoveltyScore: { value: 0, state: 'measured_zero' },
        assetsInCooldown: { value: 0, state: 'measured_zero' },
        qualityGateRejectionCount: { value: 0, state: 'measured_zero' },
        updatedAt: new Date().toISOString(),
      }),
    ).toThrow();
  });
});
