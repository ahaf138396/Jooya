import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { healthz, readyz, fetchSources, fetchSourceStatsList } from "../api/client";
import { MetricCard } from "../components/MetricCard";
import { LoadingState } from "../components/LoadingState";
import { ErrorState } from "../components/ErrorState";
import { PageHeader } from "../components/PageHeader";
import type { SourceRead, StatsRead } from "../types/generated";
import { isHealthyHealthz, isReadyReadyz } from "../utils/healthStatus";

interface SourceStatsRow {
  source: SourceRead;
  stats?: StatsRead;
}

export default function OverviewPage() {
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [statsMap, setStatsMap] = useState<Record<number, StatsRead>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [healthStatus, setHealthStatus] = useState<{ healthz: string; readyz: string }>({ healthz: "unknown", readyz: "unknown" });

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      const sourceList = await fetchSources({ page_size: 1000 });
      setSources(sourceList.items);

      const statsList = await fetchSourceStatsList();
      const statsObject = statsList.reduce((acc, stat) => {
        acc[stat.source_id] = stat;
        return acc;
      }, {} as Record<number, StatsRead>);
      setStatsMap(statsObject);

      const [h, r] = await Promise.all([healthz(), readyz()]);
      setHealthStatus({ healthz: h.status, readyz: r.status });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const rows: SourceStatsRow[] = useMemo(
    () => sources.map((source) => ({ source, stats: statsMap[source.id] })),
    [sources, statsMap]
  );

  const aggregated = useMemo(() => {
    const totals = rows.reduce(
      (acc, row) => {
        if (row.stats) {
          acc.discovered += row.stats.total_discovered_urls;
          acc.scheduled += row.stats.total_scheduled_urls;
          acc.failed += row.stats.total_failed_urls;
          acc.successRates.push(row.stats.success_rate ?? null);
        }
        if (row.source.is_active) acc.active += 1;
        else acc.inactive += 1;
        return acc;
      },
      { discovered: 0, scheduled: 0, failed: 0, active: 0, inactive: 0, successRates: [] as Array<number | null> }
    );
    const validRates = totals.successRates.filter((v): v is number => v !== null && !Number.isNaN(v));
    const avgSuccess = validRates.length
      ? `${Math.round((validRates.reduce((a, b) => a + b, 0) / validRates.length) * 100)}%`
      : "N/A";
    return { ...totals, avgSuccess };
  }, [rows]);

  const discoveredChart = rows
    .filter((r) => r.stats)
    .map((r) => ({ name: r.source.name, discovered: r.stats?.total_discovered_urls ?? 0 }));
  const successChart = rows
    .filter((r) => r.stats && r.stats.success_rate !== null && r.stats.success_rate !== undefined)
    .map((r) => ({ name: r.source.name, success: Math.round((r.stats?.success_rate ?? 0) * 100) }));

  if (loading) return <LoadingState label="Loading dashboard…" />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      <PageHeader title="Overview" description="Operations overview for Jooya Radar" />

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <MetricCard title="Total Sources" value={sources.length} subtitle={`${aggregated.active} active / ${aggregated.inactive} inactive`} />
        <MetricCard title="Discovered URLs" value={aggregated.discovered.toLocaleString()} />
        <MetricCard title="Scheduled URLs" value={aggregated.scheduled.toLocaleString()} />
        <MetricCard title="Failed URLs" value={aggregated.failed.toLocaleString()} />
        <MetricCard title="Avg Success Rate" value={aggregated.avgSuccess} />
        <MetricCard
          title="Health"
          value={
            <div className="flex gap-2 text-sm">
              <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold ${isHealthyHealthz(healthStatus.healthz) ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>
                Healthz: {healthStatus.healthz}
              </span>
              <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold ${isReadyReadyz(healthStatus.readyz) ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"}`}>
                Readyz: {healthStatus.readyz}
              </span>
            </div>
          }
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-base font-semibold text-gray-900">Discovered URLs per source</h3>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={discoveredChart} margin={{ top: 8, right: 16, left: 0, bottom: 32 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" angle={-20} textAnchor="end" height={60} interval={0} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="discovered" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-base font-semibold text-gray-900">Success rate by source</h3>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={successChart} margin={{ top: 8, right: 16, left: 0, bottom: 32 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" angle={-20} textAnchor="end" height={60} interval={0} />
                <YAxis domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} />
                <Tooltip formatter={(v: number) => `${v}%`} />
                <Bar dataKey="success" fill="#16a34a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-100 px-4 py-3">
          <h3 className="text-base font-semibold text-gray-900">Sources & Stats</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3 text-left">Name</th>
                <th className="px-4 py-3 text-left">Kind</th>
                <th className="px-4 py-3 text-left">Active</th>
                <th className="px-4 py-3 text-left">Discovered</th>
                <th className="px-4 py-3 text-left">Scheduled</th>
                <th className="px-4 py-3 text-left">Failed</th>
                <th className="px-4 py-3 text-left">Success</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {rows.map(({ source, stats }) => (
                <tr key={source.id} className="bg-white">
                  <td className="px-4 py-3 font-medium text-gray-900">{source.name}</td>
                  <td className="px-4 py-3 text-xs font-semibold">
                    <span className="rounded-full bg-blue-50 px-2 py-1 text-blue-700">{source.kind}</span>
                  </td>
                  <td className="px-4 py-3 text-xs font-semibold">
                    <span className={`rounded-full px-2 py-1 ${source.is_active ? "bg-green-50 text-green-700" : "bg-gray-50 text-gray-600"}`}>
                      {source.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_discovered_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_scheduled_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_failed_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.success_rate !== undefined && stats?.success_rate !== null ? `${Math.round(stats.success_rate * 100)}%` : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
