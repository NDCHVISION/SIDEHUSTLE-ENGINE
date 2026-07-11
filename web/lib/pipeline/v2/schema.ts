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
