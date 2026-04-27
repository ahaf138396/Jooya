import { useEffect, useMemo, useState } from "react";
import { fetchFrontierSample, fetchSources } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import type { FrontierEntry, FrontierStatus, SourceRead } from "../types/generated";

const statusColors: Record<FrontierStatus, string> = {
  PENDING: "bg-gray-100 text-gray-700",
  SCHEDULED: "bg-blue-100 text-blue-800",
  IN_PROGRESS: "bg-indigo-100 text-indigo-800",
  DONE: "bg-green-100 text-green-800",
  FAILED: "bg-red-100 text-red-700",
  SKIPPED_ROBOTS: "bg-amber-100 text-amber-800",
};

export default function FrontierPage() {
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [entries, setEntries] = useState<FrontierEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState<{ source_id: number | null; status: FrontierStatus | "all"; limit: number }>(
    { source_id: null, status: "all", limit: 10 }
  );

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const [sourceList, sample] = await Promise.all([
        fetchSources({ page_size: 1000 }),
        fetchFrontierSample({
          source_id: filters.source_id,
          status: filters.status === "all" ? null : filters.status,
          limit: filters.limit,
        }),
      ]);
      setSources(sourceList.items);
      setEntries(sample);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load frontier");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const applyFilters = () => load();

  const statusCounts = useMemo(() => {
    const counts: Record<FrontierStatus, number> = {
      PENDING: 0,
      SCHEDULED: 0,
      IN_PROGRESS: 0,
      DONE: 0,
      FAILED: 0,
      SKIPPED_ROBOTS: 0,
    };
    entries.forEach((e) => (counts[e.status] = (counts[e.status] ?? 0) + 1));
    return counts;
  }, [entries]);

  if (loading) return <LoadingState label="Loading frontier sample…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Frontier Debug"
        description="Sample crawl frontier entries to inspect queue state."
        actions={
          <button
            onClick={applyFilters}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          >
            Refresh sample
          </button>
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <select
          value={filters.source_id ?? ""}
          onChange={(e) => setFilters((f) => ({ ...f, source_id: e.target.value ? Number(e.target.value) : null }))}
          className="rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
        >
          <option value="">All sources</option>
          {sources.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
        <select
          value={filters.status}
          onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value as FrontierStatus | "all" }))}
          className="rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
        >
          <option value="all">All statuses</option>
          <option value="PENDING">PENDING</option>
          <option value="SCHEDULED">SCHEDULED</option>
          <option value="IN_PROGRESS">IN_PROGRESS</option>
          <option value="DONE">DONE</option>
          <option value="FAILED">FAILED</option>
          <option value="SKIPPED_ROBOTS">SKIPPED_ROBOTS</option>
        </select>
        <input
          type="number"
          value={filters.limit}
          onChange={(e) => setFilters((f) => ({ ...f, limit: Number(e.target.value) }))}
          className="w-24 rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
          min={1}
          max={200}
        />
      </div>

      <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h3 className="text-base font-semibold text-gray-900">Counts by status (sample)</h3>
        <div className="mt-3 grid grid-cols-2 gap-2 md:grid-cols-3 lg:grid-cols-6">
          {Object.entries(statusCounts).map(([status, count]) => (
            <div key={status} className="rounded-md border border-gray-100 bg-gray-50 px-3 py-2 text-sm text-gray-700">
              <p className="text-xs font-semibold text-gray-500">{status}</p>
              <p className="text-lg font-semibold text-gray-900">{count}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3 text-left">ID</th>
                <th className="px-4 py-3 text-left">URL</th>
                <th className="px-4 py-3 text-left">Source</th>
                <th className="px-4 py-3 text-left">Depth</th>
                <th className="px-4 py-3 text-left">Priority</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-left">Error category</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {entries.map((entry, idx) => (
                <tr key={entry.id} className={idx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                  <td className="px-4 py-3 font-mono text-xs text-gray-600">{entry.id}</td>
                  <td className="max-w-lg truncate px-4 py-3 text-blue-700 underline decoration-blue-200 decoration-2 hover:text-blue-800">
                    <a href={entry.url} target="_blank" rel="noreferrer">
                      {entry.url}
                    </a>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{entry.source_id}</td>
                  <td className="px-4 py-3 text-gray-700">{entry.depth}</td>
                  <td className="px-4 py-3 text-gray-700">{entry.priority}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${statusColors[entry.status]}`}>
                      {entry.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{entry.error_category ?? "—"}</td>
                </tr>
              ))}
              {entries.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-6 text-center text-sm text-gray-500">
                    No frontier entries for the selected filters.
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
