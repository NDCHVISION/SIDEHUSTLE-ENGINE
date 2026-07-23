/**
 * web/lib/pipeline/v2/schema.ts
 * TypeScript mirror of youtube/v2/schema.py's DataState and record types.
 *
 * DataState values must match the Python enum exactly — see
 * DATA_STATE_VALUES below and its parity test in __tests__/schema.test.ts.
 * This is what makes "never represent estimated/placeholder/stale/
 * unavailable data as live" enforceable across both the pipeline and the
 * dashboard, not just documented in one place.
 */

import { z } from 'zod';

// ── Data-state truth model ───────────────────────────────────────────────

export const DATA_STATE_VALUES = [
  'live',
  'measured_zero',
  'unavailable',
  'api_error',
  'unauthorized',
  'stale',
  'estimated',
  'placeholder',
] as const;

export const DataStateSchema = z.enum(DATA_STATE_VALUES);
export type DataState = z.infer<typeof DataStateSchema>;

/** A value that never appears without its trust label sitting next to it. */
export const LabeledMetricSchema = z.object({
  value: z.number().nullable(),
  state: DataStateSchema,
  source: z.string().optional(),
  formula: z.string().optional(), // populated when state === "estimated"
});
export type LabeledMetric = z.infer<typeof LabeledMetricSchema>;

// ── Visual Health ─────────────────────────────────────────────────────────

export const VisualHealthSchema = z.object({
  channel: z.enum(['finance', 'tech', 'luxury']),
  aiGenerationSuccessRate: LabeledMetricSchema,
  stockFallbackRate: LabeledMetricSchema,
  screenRecordingUsageRate: LabeledMetricSchema,
  exactDuplicateRate: LabeledMetricSchema,
  nearDuplicateRate: LabeledMetricSchema,
  archetypeFatigueScore: LabeledMetricSchema,
  firstFrameSimilarityScore: LabeledMetricSchema,
  meanSemanticRelevanceScore: LabeledMetricSchema,
  meanVisualNoveltyScore: LabeledMetricSchema,
  assetsInCooldown: LabeledMetricSchema,
  qualityGateRejectionCount: LabeledMetricSchema,
  updatedAt: z.string(), // ISO timestamp
});
export type VisualHealth = z.infer<typeof VisualHealthSchema>;

// ── Analytics completeness ─────────────────────────────────────────────────

export const CAPTURE_HORIZONS = ['1h', '6h', '24h', '72h', '7d', '30d'] as const;

export const AnalyticsCompletenessSchema = z.object({
  channel: z.enum(['finance', 'tech', 'luxury']),
  horizon: z.enum(CAPTURE_HORIZONS),
  expectedCount: z.number().int().nonnegative(),
  capturedCount: z.number().int().nonnegative(),
  completenessPct: z.number().min(0).max(100),
});
export type AnalyticsCompleteness = z.infer<typeof AnalyticsCompletenessSchema>;

// ── Content queue ───────────────────────────────────────────────────────

export const UPLOAD_STATUS_VALUES = [
  'draft', 'pending_review', 'approved', 'rejected', 'queued', 'uploaded', 'upload_failed',
] as const;

export const ContentQueueItemSchema = z.object({
  videoId: z.string(),
  channel: z.enum(['finance', 'tech', 'luxury']),
  title: z.string(),
  uploadStatus: z.enum(UPLOAD_STATUS_VALUES),
  requiresHumanReview: z.boolean(),
  failedCheckCount: z.number().int().nonnegative(),
  warnedCheckCount: z.number().int().nonnegative(),
  createdAt: z.string(),
});
export type ContentQueueItem = z.infer<typeof ContentQueueItemSchema>;

// ── Alerts ───────────────────────────────────────────────────────────────

export const ALERT_TYPES = [
  'analytics_fetch_failure',
  'no_successful_pipeline_run',
  'credential_failure',
  'upload_failure',
  'static_video_detected',
  'abnormal_duplicate_rate',
  'asset_generation_fallback',
  'missing_channel_data',
] as const;

export const AlertSchema = z.object({
  type: z.enum(ALERT_TYPES),
  channel: z.enum(['finance', 'tech', 'luxury']).optional(),
  message: z.string(),
  severity: z.enum(['info', 'warning', 'critical']),
  firedAt: z.string(),
});
export type Alert = z.infer<typeof AlertSchema>;

// ── Per-record schema versions ───────────────────────────────────────────
// Mirrors youtube/v2/schema.py's *_SCHEMA_VERSION constants and
// CURRENT_VERSIONS dict exactly — kept as literal values here (not
// imported — cross-language) so a parity test fails loudly if either side
// bumps a version without the other being updated. See
// __tests__/schema.test.ts and docs/v2/DATA_MODEL.md.
export const SCHEMA_VERSIONS = {
  VideoRecord: 2,
  SceneRecord: 1,
  AssetRecord: 2,
  PerformanceSnapshot: 2,
  ExperimentRecord: 1,
  UploadIntent: 1,
} as const;

// ── MetricValue ───────────────────────────────────────────────────────────
// TS mirror of youtube/v2/schema.py's MetricValue dataclass. Distinct from
// LabeledMetric above (which predates this pass and is used by
// VisualHealth) — MetricValue additionally carries measured_at and a
// confidence that is only ever set alongside state === 'estimated'.
export const MetricValueSchema = z
  .object({
    value: z.number().nullable(),
    state: DataStateSchema,
    measuredAt: z.string(),
    source: z.string().nullable().optional(),
    confidence: z.number().min(0).max(1).nullable().optional(),
  })
  .refine(
    (m) => !(m.confidence != null && m.state !== 'estimated'),
    { message: 'confidence is only meaningful when state === "estimated"' },
  );
export type MetricValue = z.infer<typeof MetricValueSchema>;

// ── VideoRecord ───────────────────────────────────────────────────────────
// Full mirror of youtube/v2/schema.py's VideoRecord, including the v2
// lineage fields (pipeline_run_id..idempotency_key) added in the hardening
// pass. All lineage fields are optional/nullable, matching the Python
// side's additive, backward-compatible migration (_migrate_video_v1_to_v2).
export const VideoRecordSchema = z.object({
  videoId: z.string(),
  channel: z.enum(['finance', 'tech', 'luxury']),
  title: z.string(),
  formatId: z.string(),
  topicId: z.string(),
  topicCluster: z.string(),
  question: z.string(),
  evidenceType: z.enum(['calculation', 'demonstration', 'factual_claim']),
  hookId: z.string(),
  hookType: z.string(),
  promptVersion: z.string(),
  modelProvider: z.string(),
  modelName: z.string(),
  voiceProvider: z.enum(['elevenlabs', 'gtts']),
  durationSeconds: z.number(),
  wordCount: z.number().int(),
  sceneCount: z.number().int(),
  ctaType: z.enum(['subscribe', 'tool', 'affiliate', 'none']).default('subscribe'),
  monetizationMode: z.enum(['growth_priority', 'affiliate_priority']).default('growth_priority'),
  publicationTime: z.string().nullable().optional(),
  proofAsset: z.string().nullable().optional(),
  scriptVersion: z.number().int().default(1),
  voiceId: z.string().nullable().optional(),
  affiliateId: z.string().nullable().optional(),
  uploadStatus: z
    .enum(['draft', 'pending_review', 'approved', 'rejected', 'queued', 'uploaded', 'upload_failed'])
    .default('draft'),
  analyticsStatus: DataStateSchema.default('unavailable'),
  youtubeVideoId: z.string().nullable().optional(),
  createdAt: z.string(),
  updatedAt: z.string(),

  // ── Pipeline lineage (v2) ──
  pipelineRunId: z.string().nullable().optional(),
  experimentId: z.string().nullable().optional(),
  revisionId: z.string().nullable().optional(),
  parentVideoId: z.string().nullable().optional(),
  generationId: z.string(),
  uploadAttemptId: z.string().nullable().optional(),
  contentFingerprint: z.string().nullable().optional(),
  idempotencyKey: z.string().nullable().optional(),

  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.VideoRecord),
});
export type VideoRecord = z.infer<typeof VideoRecordSchema>;

// ── SceneRecord ───────────────────────────────────────────────────────────
export const MEDIA_TYPE_VALUES = [
  'motion_graphic', 'chart', 'diagram', 'generated_still', 'ai_video',
  'licensed_stock', 'screen_recording', 'screenshot', 'typography', 'branded_component',
] as const;

export const SceneRecordSchema = z.object({
  sceneId: z.string(),
  videoId: z.string(),
  narrationStart: z.number(),
  narrationEnd: z.number(),
  purpose: z.string(),
  visualSubject: z.string(),
  visualAction: z.string(),
  mediaType: z.enum(MEDIA_TYPE_VALUES),
  expectedDuration: z.number(),
  transitionReason: z.string(),
  sourceAssetIds: z.array(z.string()).default([]),
  searchQuery: z.string().nullable().optional(),
  generationPrompt: z.string().nullable().optional(),
  negativePrompt: z.string().nullable().optional(),
  semanticRelevanceScore: z.number().nullable().optional(),
  noveltyScore: z.number().nullable().optional(),
  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.SceneRecord),
});
export type SceneRecord = z.infer<typeof SceneRecordSchema>;

// ── AssetRecord ───────────────────────────────────────────────────────────
export const ASSET_SOURCE_VALUES = [
  'pexels', 'pixabay', 'generated', 'screen_recording', 'branded_component', 'kling',
] as const;

export const LICENSE_STATUS_VALUES = [
  'confirmed_free', 'confirmed_licensed', 'pending_verification', 'unknown',
] as const;

export const AssetRecordSchema = z.object({
  assetId: z.string(),
  sourceProvider: z.enum(ASSET_SOURCE_VALUES),
  localPathOrStorageKey: z.string(),
  fileHash: z.string(),
  channel: z.string(),
  visualArchetype: z.string(),
  sourceUrl: z.string().nullable().optional(),
  providerAssetId: z.string().nullable().optional(),
  perceptualHashes: z.array(z.string()).default([]),
  embeddingReference: z.string().nullable().optional(),
  firstUsedAt: z.string(),
  lastUsedAt: z.string(),
  useCount: z.number().int().default(1),
  cooldownUntil: z.string().nullable().optional(),
  licenseMetadata: z.record(z.string(), z.any()).default({}),
  generationPromptVersion: z.string().nullable().optional(),

  // ── Asset lineage (v2) ──
  licenseStatus: z.enum(LICENSE_STATUS_VALUES).default('unknown'),
  commercialRights: z.boolean().default(false),
  verificationTimestamp: z.string().nullable().optional(),
  providerMetadata: z.record(z.string(), z.any()).default({}),
  videosUsedIn: z.array(z.string()).default([]),
  cooldownHistory: z.array(z.record(z.string(), z.string())).default([]),

  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.AssetRecord),
});
export type AssetRecord = z.infer<typeof AssetRecordSchema>;

// ── PerformanceSnapshot ───────────────────────────────────────────────────
// The 8 metrics upgraded to MetricValue in v2 (average_view_duration ..
// subscribers_gained) are optional at the field level: `undefined`/absent
// still means "not attempted for this snapshot," distinct from a present
// MetricValue carrying state === 'unavailable' — mirrors the Python
// Optional[MetricValue] = None convention exactly.
export const PerformanceSnapshotSchema = z.object({
  videoId: z.string(),
  hoursSincePublish: z.number(),
  source: z.string(),
  status: DataStateSchema,
  views: z.number().nullable().optional(),
  viewsState: DataStateSchema.default('unavailable'),
  shownInFeed: z.number().nullable().optional(),
  shownInFeedState: DataStateSchema.default('unavailable'),
  viewedVsSwiped: z.number().nullable().optional(),
  viewedVsSwipedState: DataStateSchema.default('unavailable'),

  averageViewDuration: MetricValueSchema.nullable().optional(),
  averagePercentageViewed: MetricValueSchema.nullable().optional(),
  completionRate: MetricValueSchema.nullable().optional(),
  estimatedRewatchRate: MetricValueSchema.nullable().optional(),
  likes: MetricValueSchema.nullable().optional(),
  comments: MetricValueSchema.nullable().optional(),
  shares: MetricValueSchema.nullable().optional(),
  subscribersGained: MetricValueSchema.nullable().optional(),

  trafficSources: z.record(z.string(), z.number()).nullable().optional(),
  capturedAt: z.string(),
  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.PerformanceSnapshot),
});
export type PerformanceSnapshot = z.infer<typeof PerformanceSnapshotSchema>;

// ── ExperimentRecord ──────────────────────────────────────────────────────
export const EXPERIMENT_RESULT_VALUES = [
  'pending', 'promote', 'continue_testing', 'revise', 'cool_down', 'retire',
] as const;

export const ExperimentRecordSchema = z.object({
  experimentId: z.string(),
  channel: z.string(),
  hypothesis: z.string(),
  controlFormat: z.string(),
  treatmentFormat: z.string(),
  changedVariable: z.string(),
  successMetrics: z.array(z.string()),
  minimumSample: z.number().int(),
  startDate: z.string(),
  endDate: z.string().nullable().optional(),
  result: z.enum(EXPERIMENT_RESULT_VALUES).nullable().default('pending'),
  confidence: z.number().nullable().optional(),
  decision: z.string().nullable().optional(),
  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.ExperimentRecord),
});
export type ExperimentRecord = z.infer<typeof ExperimentRecordSchema>;

// ── UploadIntent ──────────────────────────────────────────────────────────
// Mirrors youtube/v2/schema.py's UploadIntent, added in the hardening pass
// for the idempotent-upload system (youtube/v2/idempotency.py).
export const UPLOAD_INTENT_STATUS_VALUES = ['in_progress', 'succeeded', 'failed'] as const;

export const UploadIntentSchema = z.object({
  uploadIntentId: z.string(),
  videoId: z.string(),
  idempotencyKey: z.string(),
  channel: z.string(),
  status: z.enum(UPLOAD_INTENT_STATUS_VALUES).default('in_progress'),
  attemptCount: z.number().int().default(1),
  youtubeVideoId: z.string().nullable().optional(),
  lastError: z.string().nullable().optional(),
  startedAt: z.string(),
  updatedAt: z.string(),
  schemaVersion: z.number().int().default(SCHEMA_VERSIONS.UploadIntent),
});
export type UploadIntent = z.infer<typeof UploadIntentSchema>;
