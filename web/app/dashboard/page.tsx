import type { Metadata } from 'next';
import Nav from '@/components/Nav';
import ChannelCard from '@/components/dashboard/ChannelCard';
import MetricsBar from '@/components/dashboard/MetricsBar';
import EarningsPanel from '@/components/dashboard/EarningsPanel';
import { getDashboardSummary } from '@/lib/pipeline';

export const revalidate = 300;

export const metadata: Metadata = {
  title: 'Pipeline Dashboard — NDCH-SH',
  description: 'Live pipeline status, upload tracking, A/B test queue, and revenue.',
  robots: { index: false, follow: false },
};

export default async function DashboardPage() {
  const summary = await getDashboardSummary();
  const { channels, todayUploads, targetUploads, pendingABTests, earnings, estimatedRevenue } = summary;

  const anyFailing = channels.some(c => c.health === 'failing');
  const allHealthy = channels.every(c => c.health === 'healthy');

  return (
    <>
      <Nav />

      <main className="px-6 md:px-14 lg:px-20 py-16 max-w-[1400px] mx-auto space-y-10">

        {/* Page header */}
        <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
          <div>
            <p className="font-mono text-[10px] tracking-[0.4em] uppercase text-brand-white/30 mb-2">
              NDCH-SH v1.0
            </p>
            <h1 className="font-display text-[clamp(2rem,5vw,4rem)] text-brand-white uppercase leading-none tracking-wide">
              Pipeline
            </h1>
          </div>

          {/* System status pill */}
          <div className={`flex items-center gap-2 px-4 py-2 border self-start sm:self-auto ${
            anyFailing
              ? 'border-brand-crimson/40 bg-brand-crimson/5'
              : allHealthy
                ? 'border-brand-gold/40 bg-brand-gold/5'
                : 'border-brand-white/10 bg-brand-white/5'
          }`}>
            <span className={`block w-2 h-2 rounded-full ${
              anyFailing ? 'bg-brand-crimson animate-ping' :
              allHealthy ? 'bg-brand-gold' : 'bg-amber-400'
            }`} />
            <span className={`font-mono text-[10px] tracking-[0.25em] uppercase ${
              anyFailing ? 'text-brand-crimson' :
              allHealthy ? 'text-brand-gold' : 'text-amber-400'
            }`}>
              {anyFailing ? 'Degraded' : allHealthy ? 'All systems go' : 'Partial'}
            </span>
          </div>
        </div>

        {/* Metrics bar */}
        <MetricsBar
          todayUploads={todayUploads}
          targetUploads={targetUploads}
          pendingABTests={pendingABTests}
        />

        {/* Channel cards */}
        <section>
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/30 mb-4">
            Channels
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {channels.map((status, i) => (
              <div key={status.channel} style={{ animationDelay: `${i * 80}ms` }}>
                <ChannelCard status={status} />
              </div>
            ))}
          </div>
        </section>

        {/* Revenue */}
        <section>
          <p className="font-mono text-[10px] tracking-[0.3em] uppercase text-brand-white/30 mb-4">
            Revenue
          </p>
          <div className="max-w-xl">
            <EarningsPanel earnings={earnings} estimatedRevenue={estimatedRevenue} />
          </div>
        </section>

        <p className="font-mono text-[9px] text-brand-white/15 tracking-[0.2em] uppercase">
          Data refreshes every 5 minutes · YouTube revenue is an estimate based on RPM × views
        </p>

      </main>
    </>
  );
}
