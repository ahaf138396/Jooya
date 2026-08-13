import { useEffect, useState } from "react";
import { fetchSources, forceRecrawl, runSchedulerOnce } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import type { SourceRead, SchedulerRunResponse } from "../types/generated";

interface LogEntry extends SchedulerRunResponse {
  timestamp: string;
}

export default function SchedulerPage() {
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [selectedSource, setSelectedSource] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [actionLoading, setActionLoading] = useState<"run-once" | "force-recrawl" | null>(null);

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchSources({ page_size: 1000 });
      setSources(data.items);
      setSelectedSource(data.items[0]?.id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sources");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleRunOnce = async () => {
    try {
      setActionLoading("run-once");
      setError(null);
      const res = await runSchedulerOnce();
      setMessage(`Scheduler processed ${res.sources} sources, scheduled ${res.scheduled} URLs.`);
      setLogs((prev) => [{ ...res, timestamp: new Date().toISOString() }, ...prev]);
    } catch (err) {
      setMessage(null);
      setError(err instanceof Error ? err.message : "Failed to run scheduler");
    } finally {
      setActionLoading(null);
    }
  };

  const handleForceRecrawl = async () => {
    if (!selectedSource) return;
    try {
      setActionLoading("force-recrawl");
      setError(null);
      const res = await forceRecrawl(selectedSource);
      setMessage(`${res.operation} → ${res.status} (count: ${res.count})`);
    } catch (err) {
      setMessage(null);
      setError(err instanceof Error ? err.message : "Failed to force recrawl");
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) return <LoadingState label="Loading scheduler controls…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader title="Scheduler" description="Manually trigger scheduling operations." />

      {message && <div className="rounded-md bg-green-50 px-4 py-2 text-sm text-green-700">{message}</div>}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <h3 className="text-base font-semibold text-gray-900">Global controls</h3>
          <p className="mt-1 text-sm text-gray-600">Run the scheduler once across all sources.</p>
          <button
            onClick={handleRunOnce}
            className="mt-3 rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-70"
            disabled={actionLoading !== null}
          >
            {actionLoading === "run-once" ? "Running…" : "Run scheduler once"}
          </button>
        </div>
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <h3 className="text-base font-semibold text-gray-900">Per-source controls</h3>
          <div className="mt-2 flex flex-col gap-2">
            <label className="text-sm text-gray-700">Source</label>
            <select
              value={selectedSource ?? ""}
              onChange={(e) => setSelectedSource(e.target.value ? Number(e.target.value) : null)}
              className="rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
            >
              {sources.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <button
              onClick={handleForceRecrawl}
              className="rounded-md bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700 hover:bg-indigo-100 disabled:cursor-not-allowed disabled:opacity-70"
              disabled={actionLoading !== null || !selectedSource}
            >
              {actionLoading === "force-recrawl" ? "Requesting…" : "Force recrawl"}
            </button>
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h3 className="text-base font-semibold text-gray-900">Run history</h3>
        <table className="mt-3 min-w-full divide-y divide-gray-200 text-sm">
          <thead className="bg-gray-50 text-xs uppercase text-gray-500">
            <tr>
              <th className="px-4 py-2 text-left">Timestamp</th>
              <th className="px-4 py-2 text-left">Sources</th>
              <th className="px-4 py-2 text-left">Scheduled URLs</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {logs.map((log, idx) => (
              <tr key={log.timestamp} className={idx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                <td className="px-4 py-2 text-gray-700">{new Date(log.timestamp).toLocaleString()}</td>
                <td className="px-4 py-2 text-gray-700">{log.sources}</td>
                <td className="px-4 py-2 text-gray-700">{log.scheduled}</td>
              </tr>
            ))}
            {logs.length === 0 && (
              <tr>
                <td colSpan={3} className="px-4 py-6 text-center text-sm text-gray-500">
                  No runs recorded yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
