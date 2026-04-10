import {
  getAllChannelLastRuns,
  getPipelineRuns,
  getPendingABTests,
  getLatestEarnings,
} from './kv';
import {
  CHANNELS,
  CHANNEL_RPM,
  type ChannelStatus,
  type DashboardSummary,
} from './schema';

export * from './kv';
export * from './schema';

// ── Health derivation ────────────────────────────────────────
function deriveHealth(hoursAgo: number | null, status?: string): ChannelStatus['health'] {
  if (hoursAgo === null) return 'unknown';
  if (status === 'failed') return 'failing';
  if (hoursAgo <= 10)  return 'healthy';
  if (hoursAgo <= 26)  return 'stale';
  return 'failing';
}

// ── Main summary ─────────────────────────────────────────────
export async function getDashboardSummary(): Promise<DashboardSummary> {
  const [lastRuns, recentRuns, pendingTests, earnings] = await Promise.all([
    getAllChannelLastRuns(),
    getPipelineRuns(20),
    getPendingABTests(),
    getLatestEarnings(),
  ]);

  const now = Date.now();

  const channels: ChannelStatus[] = CHANNELS.map(channel => {
    const run = lastRuns[channel] ?? null;
    let hoursAgo: number | null = null;
    if (run?.timestamp) {
      const ms = now - new Date(run.timestamp).getTime();
      hoursAgo = ms / 1000 / 60 / 60;
    }
    return {
      channel,
      health:   deriveHealth(hoursAgo, run?.status),
      hoursAgo: hoursAgo !== null ? Math.round(hoursAgo * 10) / 10 : null,
      lastRun:  run,
    };
  });

  // Uploads today — runs with a timestamp in the last 24h
  const cutoff = now - 24 * 60 * 60 * 1000;
  const todayUploads = recentRuns.filter(r => {
    if (!r.timestamp) return false;
    return new Date(r.timestamp).getTime() > cutoff;
  }).length;

  // YouTube estimated revenue (30 days)
  const estimatedRevenue = (() => {
    const totals: Record<string, number> = { finance: 0, tech: 0, luxury: 0 };
    for (const run of recentRuns) {
      const ch = run.channel as keyof typeof totals;
      if (!totals[ch] === undefined) continue;
      const views = run.views ?? 200;
      const rpm   = CHANNEL_RPM[ch as keyof typeof CHANNEL_RPM] ?? 10;
      totals[ch] += (views * rpm) / 1000;
    }
    const total = totals.finance + totals.tech + totals.luxury;
    return { finance: totals.finance, tech: totals.tech, luxury: totals.luxury, total };
  })();

  return {
    channels,
    todayUploads,
    targetUploads: 9, // 3 channels × 3 videos
    pendingABTests: pendingTests.filter(t => !t.evaluated).length,
    earnings,
    estimatedRevenue,
  };
}
