import { Redis } from '@upstash/redis';
import type { ZodSchema } from 'zod';
import {
  PipelineRunSchema,
  ABTestSchema,
  EarningsSnapshotSchema,
  type PipelineRun,
  type ABTest,
  type EarningsSnapshot,
  CHANNELS,
} from './schema';

// ── Client (lazy — only instantiated when env vars are present) ──
let _redis: Redis | null = null;

function getRedis(): Redis | null {
  if (_redis) return _redis;
  const url   = process.env.UPSTASH_REDIS_REST_URL;
  const token = process.env.UPSTASH_REDIS_REST_TOKEN;
  if (!url || !token) return null;
  _redis = new Redis({ url, token });
  return _redis;
}

// ── Safe parse helper ────────────────────────────────────────
function parse<T>(schema: ZodSchema<T>, raw: unknown): T | null {
  if (raw == null) return null;
  const data = typeof raw === 'string' ? JSON.parse(raw) : raw;
  const result = schema.safeParse(data);
  return result.success ? result.data : null;
}

// ── Reads ────────────────────────────────────────────────────

export async function getPipelineRuns(limit = 50): Promise<PipelineRun[]> {
  const r = getRedis();
  if (!r) return [];
  try {
    const raw = await r.lrange('pipeline:runs', 0, limit - 1);
    return raw
      .map(item => parse(PipelineRunSchema, item))
      .filter((x): x is PipelineRun => x !== null);
  } catch { return []; }
}

export async function getChannelLastRun(channel: string): Promise<PipelineRun | null> {
  const r = getRedis();
  if (!r) return null;
  try {
    const raw = await r.get(`channel:last:${channel}`);
    return parse(PipelineRunSchema, raw);
  } catch { return null; }
}

export async function getAllChannelLastRuns(): Promise<Record<string, PipelineRun | null>> {
  const r = getRedis();
  if (!r) return Object.fromEntries(CHANNELS.map(c => [c, null]));
  try {
    const results = await Promise.all(
      CHANNELS.map(c => r.get(`channel:last:${c}`))
    );
    return Object.fromEntries(
      CHANNELS.map((c, i) => [c, parse(PipelineRunSchema, results[i])])
    );
  } catch { return Object.fromEntries(CHANNELS.map(c => [c, null])); }
}

export async function getPendingABTests(): Promise<ABTest[]> {
  const r = getRedis();
  if (!r) return [];
  try {
    const raw = await r.get('pipeline:ab_tests');
    if (!raw) return [];
    const data = typeof raw === 'string' ? JSON.parse(raw) : raw;
    if (!Array.isArray(data)) return [];
    return data
      .map(item => parse(ABTestSchema, item))
      .filter((x): x is ABTest => x !== null);
  } catch { return []; }
}

export async function getLatestEarnings(): Promise<EarningsSnapshot | null> {
  const r = getRedis();
  if (!r) return null;
  try {
    const raw = await r.get('earnings:latest');
    return parse(EarningsSnapshotSchema, raw);
  } catch { return null; }
}
