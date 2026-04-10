import { z } from 'zod';

export const CHANNELS = ['finance', 'tech', 'luxury'] as const;
export type Channel = (typeof CHANNELS)[number];

export const CHANNEL_LABELS: Record<Channel, string> = {
  finance: 'Finance',
  tech:    'Tech',
  luxury:  'Luxury',
};

export const CHANNEL_RPM: Record<Channel, number> = {
  finance: 30,
  tech:    20,
  luxury:  10,
};

// ── Pipeline run ─────────────────────────────────────────────
export const PipelineRunSchema = z.object({
  channel:          z.string(),
  topic:            z.string().optional(),
  title_a:          z.string().optional(),
  title_b:          z.string().optional(),
  title_used:       z.enum(['a', 'b']).optional(),
  youtube_video_id: z.string().optional(),
  tiktok_ok:        z.boolean().optional(),
  instagram_ok:     z.boolean().optional(),
  status:           z.string().optional(),
  timestamp:        z.string().optional(),
  views:            z.number().optional(),
});
export type PipelineRun = z.infer<typeof PipelineRunSchema>;

// ── A/B test ─────────────────────────────────────────────────
export const ABTestSchema = z.object({
  channel:    z.string(),
  title_a:    z.string(),
  title_b:    z.string(),
  video_id:   z.string().optional(),
  started_at: z.string(),
  evaluated:  z.boolean().default(false),
});
export type ABTest = z.infer<typeof ABTestSchema>;

// ── Analytics ─────────────────────────────────────────────────
export const AnalyticsSchema = z.object({
  channel:    z.string(),
  top_topics: z.array(z.string()).optional(),
  updated_at: z.string().optional(),
});
export type Analytics = z.infer<typeof AnalyticsSchema>;

// ── Earnings ─────────────────────────────────────────────────
export const EarningsEntrySchema = z.object({
  app:     z.string(),
  balance: z.number().nullable().optional(),
  status:  z.string().optional(),
});
export type EarningsEntry = z.infer<typeof EarningsEntrySchema>;

export const EarningsSnapshotSchema = z.object({
  results:   z.array(EarningsEntrySchema),
  total_usd: z.number(),
  timestamp: z.string().optional(),
});
export type EarningsSnapshot = z.infer<typeof EarningsSnapshotSchema>;

// ── Derived ─────────────────────────────────────────────────
export const ChannelStatusSchema = z.object({
  channel:  z.enum(CHANNELS),
  health:   z.enum(['healthy', 'stale', 'failing', 'unknown']),
  hoursAgo: z.number().nullable(),
  lastRun:  PipelineRunSchema.nullable(),
});
export type ChannelStatus = z.infer<typeof ChannelStatusSchema>;

export const DashboardSummarySchema = z.object({
  channels:          z.array(ChannelStatusSchema),
  todayUploads:      z.number(),
  targetUploads:     z.number(),
  pendingABTests:    z.number(),
  earnings:          EarningsSnapshotSchema.nullable(),
  estimatedRevenue:  z.object({
    finance: z.number(),
    tech:    z.number(),
    luxury:  z.number(),
    total:   z.number(),
  }).nullable(),
});
export type DashboardSummary = z.infer<typeof DashboardSummarySchema>;
