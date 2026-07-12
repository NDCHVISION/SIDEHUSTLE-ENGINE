import { describe, expect, it } from 'vitest';
import {
  AssetRecordSchema,
  DATA_STATE_VALUES,
  DataStateSchema,
  ExperimentRecordSchema,
  LabeledMetricSchema,
  MetricValueSchema,
  PerformanceSnapshotSchema,
  SCHEMA_VERSIONS,
  SceneRecordSchema,
  UploadIntentSchema,
  VideoRecordSchema,
  VisualHealthSchema,
} from '../schema';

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

// The Python source of truth: youtube/v2/schema.py's *_SCHEMA_VERSION
// constants and CURRENT_VERSIONS dict. Kept as a literal object here (not
// imported — cross-language) so this test fails loudly if either side
// bumps a version without the other being updated, same pattern as
// PYTHON_DATA_STATE_VALUES above.
const PYTHON_CURRENT_VERSIONS = {
  VideoRecord: 2,
  SceneRecord: 1,
  AssetRecord: 2,
  PerformanceSnapshot: 2,
  ExperimentRecord: 1,
  UploadIntent: 1,
};

describe('Schema version parity with youtube/v2/schema.py CURRENT_VERSIONS', () => {
  it('matches every record type\'s schema version exactly', () => {
    expect(SCHEMA_VERSIONS).toEqual(PYTHON_CURRENT_VERSIONS);
  });
});

const now = new Date().toISOString();

describe('MetricValueSchema', () => {
  it('accepts a live metric value', () => {
    const result = MetricValueSchema.parse({ value: 42, state: 'live', measuredAt: now });
    expect(result.value).toBe(42);
  });

  it('accepts an estimated metric with confidence', () => {
    const result = MetricValueSchema.parse({
      value: 10, state: 'estimated', measuredAt: now, confidence: 0.7,
    });
    expect(result.confidence).toBe(0.7);
  });

  it('rejects confidence on a non-estimated state', () => {
    expect(() =>
      MetricValueSchema.parse({ value: 10, state: 'live', measuredAt: now, confidence: 0.7 }),
    ).toThrow();
  });

  it('rejects confidence outside [0, 1]', () => {
    expect(() =>
      MetricValueSchema.parse({ value: 10, state: 'estimated', measuredAt: now, confidence: 1.5 }),
    ).toThrow();
  });
});

describe('VideoRecordSchema', () => {
  const base = {
    videoId: 'vid_test',
    channel: 'finance' as const,
    title: 'Test video',
    formatId: 'fmt_1',
    topicId: 'top_1',
    topicCluster: 'saving',
    question: 'How much does compounding matter?',
    evidenceType: 'calculation' as const,
    hookId: 'hook_1',
    hookType: 'stat_shock',
    promptVersion: 'v1',
    modelProvider: 'openai',
    modelName: 'gpt-4o',
    voiceProvider: 'elevenlabs' as const,
    durationSeconds: 42,
    wordCount: 120,
    sceneCount: 4,
    generationId: 'gen_test',
    createdAt: now,
    updatedAt: now,
  };

  it('parses a minimal valid VideoRecord, applying defaults', () => {
    const result = VideoRecordSchema.parse(base);
    expect(result.ctaType).toBe('subscribe');
    expect(result.monetizationMode).toBe('growth_priority');
    expect(result.uploadStatus).toBe('draft');
    expect(result.schemaVersion).toBe(SCHEMA_VERSIONS.VideoRecord);
  });

  it('accepts full lineage fields', () => {
    const result = VideoRecordSchema.parse({
      ...base,
      pipelineRunId: 'run_123',
      experimentId: 'exp_1',
      revisionId: 'rev_1',
      parentVideoId: 'vid_parent',
      uploadAttemptId: 'att_1',
      contentFingerprint: 'sha256:abc',
      idempotencyKey: 'idem_1',
    });
    expect(result.pipelineRunId).toBe('run_123');
    expect(result.contentFingerprint).toBe('sha256:abc');
  });

  it('rejects an invalid channel', () => {
    expect(() => VideoRecordSchema.parse({ ...base, channel: 'nvs_series' })).toThrow();
  });

  it('rejects an invalid cta_type', () => {
    expect(() => VideoRecordSchema.parse({ ...base, ctaType: 'discount_code' })).toThrow();
  });
});

describe('SceneRecordSchema', () => {
  it('parses a minimal valid SceneRecord', () => {
    const result = SceneRecordSchema.parse({
      sceneId: 'scn_1',
      videoId: 'vid_test',
      narrationStart: 0,
      narrationEnd: 3.5,
      purpose: 'hook',
      visualSubject: 'chart',
      visualAction: 'zoom in',
      mediaType: 'chart',
      expectedDuration: 3.5,
      transitionReason: 'first scene',
    });
    expect(result.schemaVersion).toBe(SCHEMA_VERSIONS.SceneRecord);
    expect(result.sourceAssetIds).toEqual([]);
  });

  it('rejects an invalid media type', () => {
    expect(() =>
      SceneRecordSchema.parse({
        sceneId: 'scn_1', videoId: 'vid_test', narrationStart: 0, narrationEnd: 1,
        purpose: 'hook', visualSubject: 'x', visualAction: 'y',
        mediaType: 'holographic_projection', expectedDuration: 1, transitionReason: 'z',
      }),
    ).toThrow();
  });
});

describe('AssetRecordSchema', () => {
  it('parses a minimal valid AssetRecord with lineage defaults', () => {
    const result = AssetRecordSchema.parse({
      assetId: 'ast_1',
      sourceProvider: 'pexels',
      localPathOrStorageKey: '/tmp/x.mp4',
      fileHash: 'sha256:xyz',
      channel: 'finance',
      visualArchetype: 'chart_zoom',
      firstUsedAt: now,
      lastUsedAt: now,
    });
    expect(result.licenseStatus).toBe('unknown');
    expect(result.commercialRights).toBe(false);
    expect(result.videosUsedIn).toEqual([]);
    expect(result.schemaVersion).toBe(SCHEMA_VERSIONS.AssetRecord);
  });

  it('rejects an invalid source provider', () => {
    expect(() =>
      AssetRecordSchema.parse({
        assetId: 'ast_1', sourceProvider: 'shutterstock', localPathOrStorageKey: '/x',
        fileHash: 'h', channel: 'finance', visualArchetype: 'a', firstUsedAt: now, lastUsedAt: now,
      }),
    ).toThrow();
  });
});

describe('PerformanceSnapshotSchema', () => {
  it('parses a snapshot where MetricValue fields are entirely absent (not attempted)', () => {
    const result = PerformanceSnapshotSchema.parse({
      videoId: 'vid_test', hoursSincePublish: 1, source: 'studio_content', status: 'live', capturedAt: now,
    });
    expect(result.averageViewDuration).toBeUndefined();
    expect(result.viewsState).toBe('unavailable');
  });

  it('parses a snapshot with MetricValue-wrapped fields present', () => {
    const result = PerformanceSnapshotSchema.parse({
      videoId: 'vid_test', hoursSincePublish: 24, source: 'studio_content', status: 'live', capturedAt: now,
      likes: { value: 5, state: 'live', measuredAt: now },
      completionRate: { value: null, state: 'unavailable', measuredAt: now },
    });
    expect(result.likes?.value).toBe(5);
    expect(result.completionRate?.value).toBeNull();
  });
});

describe('ExperimentRecordSchema', () => {
  it('parses a minimal valid ExperimentRecord', () => {
    const result = ExperimentRecordSchema.parse({
      experimentId: 'exp_1', channel: 'finance', hypothesis: 'shorter hooks retain better',
      controlFormat: 'fmt_a', treatmentFormat: 'fmt_b', changedVariable: 'hook_length',
      successMetrics: ['retention'], minimumSample: 30, startDate: now,
    });
    expect(result.result).toBe('pending');
    expect(result.schemaVersion).toBe(SCHEMA_VERSIONS.ExperimentRecord);
  });

  it('rejects an invalid result value', () => {
    expect(() =>
      ExperimentRecordSchema.parse({
        experimentId: 'exp_1', channel: 'finance', hypothesis: 'x',
        controlFormat: 'a', treatmentFormat: 'b', changedVariable: 'hook_length',
        successMetrics: ['retention'], minimumSample: 30, startDate: now,
        result: 'ship_it',
      }),
    ).toThrow();
  });
});

describe('UploadIntentSchema', () => {
  it('parses a minimal valid UploadIntent, applying defaults', () => {
    const result = UploadIntentSchema.parse({
      uploadIntentId: 'upi_1', videoId: 'vid_test', idempotencyKey: 'idem_1', channel: 'finance',
      startedAt: now, updatedAt: now,
    });
    expect(result.status).toBe('in_progress');
    expect(result.attemptCount).toBe(1);
    expect(result.schemaVersion).toBe(SCHEMA_VERSIONS.UploadIntent);
  });

  it('rejects an invalid status', () => {
    expect(() =>
      UploadIntentSchema.parse({
        uploadIntentId: 'upi_1', videoId: 'vid_test', idempotencyKey: 'idem_1', channel: 'finance',
        startedAt: now, updatedAt: now, status: 'maybe',
      }),
    ).toThrow();
  });
});
