import { useEffect, useState } from "react";
import { fetchSourceStatsList, fetchSources } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import type { SourceRead, StatsRead } from "../types/generated";

export default function StatsPage() {
  const [rows, setRows] = useState<Array<{ source: SourceRead; stats?: StatsRead }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const sources = await fetchSources({ page_size: 1000 });
      const statsList = await fetchSourceStatsList();
      const statsMap = statsList.reduce((acc, stat) => {
        acc[stat.source_id] = stat;
        return acc;
      }, {} as Record<number, StatsRead>);
      setRows(sources.items.map((source) => ({ source, stats: statsMap[source.id] })));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load stats");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState label="Loading stats…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader title="Stats" description="Per-source crawl statistics." />
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3 text-left">Source</th>
                <th className="px-4 py-3 text-left">Discovered</th>
                <th className="px-4 py-3 text-left">Scheduled</th>
                <th className="px-4 py-3 text-left">Failed</th>
                <th className="px-4 py-3 text-left">Success rate</th>
                <th className="px-4 py-3 text-left">Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {rows.map(({ source, stats }, idx) => (
                <tr key={source.id} className={idx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                  <td className="px-4 py-3 font-medium text-gray-900">{source.name}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_discovered_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_scheduled_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.total_failed_urls.toLocaleString() ?? "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats?.success_rate !== undefined && stats?.success_rate !== null ? `${Math.round(stats.success_rate * 100)}%` : "-"}</td>
                  <td className="px-4 py-3 text-gray-700">{stats ? new Date(stats.updated_at).toLocaleString() : "-"}</td>
                </tr>
              ))}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-6 text-center text-sm text-gray-500">
                    No sources available.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
