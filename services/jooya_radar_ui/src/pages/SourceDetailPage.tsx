import { useEffect, useState } from "react";
import { fetchSourceDetail, fetchSourceStats, enableSource, disableSource, rescheduleSeeds, forceRecrawl } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import type { SourceRead, StatsRead } from "../types/generated";

const formatter = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

interface Props {
  sourceId: number | null;
  onBackToSources?: () => void;
}

export default function SourceDetailPage({ sourceId, onBackToSources }: Props) {
  const [source, setSource] = useState<SourceRead | null>(null);
  const [stats, setStats] = useState<StatsRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    if (!sourceId || Number.isNaN(sourceId) || sourceId <= 0) {
      setSource(null);
      setStats(null);
      setError(null);
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      setError(null);
      const [s, st] = await Promise.all([fetchSourceDetail(sourceId), fetchSourceStats(sourceId)]);
      setSource(s);
      setStats(st);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load source");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [sourceId]);

  const toggleActive = async () => {
    if (!source) return;
    if (source.is_active) await disableSource(source.id);
    else await enableSource(source.id);
    setMessage(source.is_active ? "Source disabled" : "Source enabled");
    await load();
  };

  const handleReschedule = async () => {
    if (!source) return;
    const res = await rescheduleSeeds(source.id);
    setMessage(`${res.operation} → ${res.status} (count: ${res.count})`);
  };

  const handleRecrawl = async () => {
    if (!source) return;
    const res = await forceRecrawl(source.id);
    setMessage(`${res.operation} → ${res.status} (count: ${res.count})`);
  };

  if (loading) return <LoadingState label="Loading source…" />;
  if (!sourceId || Number.isNaN(sourceId) || sourceId <= 0) {
    return (
      <div className="rounded-lg border border-dashed border-gray-300 bg-gray-50 p-8 text-center">
        <p className="text-base font-semibold text-gray-800">No source selected</p>
        <p className="mt-2 text-sm text-gray-600">Please select a source from the Sources page to view details.</p>
      </div>
    );
  }
  if (error || !source) return <ErrorState message={error ?? "Source not found"} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title={source.name}
        description={`Source #${source.id}`}
        actions={
          <div className="flex gap-2">
            <button
              onClick={onBackToSources}
              className="rounded-md border border-gray-200 px-4 py-2 text-sm font-semibold text-gray-700 hover:bg-gray-100"
            >
              Back to Sources
            </button>
            <button
              onClick={toggleActive}
              className={`rounded-md px-4 py-2 text-sm font-semibold ${source.is_active ? "bg-amber-50 text-amber-700" : "bg-green-50 text-green-700"}`}
            >
              {source.is_active ? "Disable" : "Enable"}
            </button>
            <button onClick={handleReschedule} className="rounded-md bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700">
              Reschedule seeds
            </button>
            <button onClick={handleRecrawl} className="rounded-md bg-purple-50 px-4 py-2 text-sm font-semibold text-purple-700">
              Force recrawl
            </button>
          </div>
        }
      />
      {message && <div className="rounded-md bg-green-50 px-4 py-2 text-sm text-green-700">{message}</div>}

      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <h3 className="text-base font-semibold text-gray-900">Source details</h3>
          <dl className="mt-3 space-y-2 text-sm text-gray-700">
            <div className="flex justify-between">
              <dt className="text-gray-500">Kind</dt>
              <dd className="font-medium">{source.kind}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Seed URL</dt>
              <dd className="font-medium text-blue-700">{source.seed_url}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Sitemap</dt>
              <dd className="font-medium">{source.sitemap_url ?? "-"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Language</dt>
              <dd className="font-medium">{source.language ?? "-"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Category</dt>
              <dd className="font-medium">{source.category ?? "-"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Priority</dt>
              <dd className="font-medium">{source.priority}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Active</dt>
              <dd className="font-medium">{source.is_active ? "Yes" : "No"}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Created</dt>
              <dd className="font-medium">{formatter.format(new Date(source.created_at))}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-gray-500">Updated</dt>
              <dd className="font-medium">{formatter.format(new Date(source.updated_at))}</dd>
            </div>
          </dl>
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <h3 className="text-base font-semibold text-gray-900">Stats</h3>
          {stats ? (
            <dl className="mt-3 space-y-2 text-sm text-gray-700">
              <div className="flex justify-between">
                <dt className="text-gray-500">Discovered URLs</dt>
                <dd className="font-medium">{stats.total_discovered_urls.toLocaleString()}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Scheduled URLs</dt>
                <dd className="font-medium">{stats.total_scheduled_urls.toLocaleString()}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Failed URLs</dt>
                <dd className="font-medium">{stats.total_failed_urls.toLocaleString()}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Success rate</dt>
                <dd className="font-medium">
                  {stats.success_rate !== null && stats.success_rate !== undefined ? `${Math.round(stats.success_rate * 100)}%` : "-"}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Last success</dt>
                <dd className="font-medium">{stats.last_success_at ? formatter.format(new Date(stats.last_success_at)) : "-"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Last failure</dt>
                <dd className="font-medium">{stats.last_failure_at ? formatter.format(new Date(stats.last_failure_at)) : "-"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-gray-500">Stats updated</dt>
                <dd className="font-medium">{formatter.format(new Date(stats.updated_at))}</dd>
              </div>
            </dl>
          ) : (
            <p className="mt-3 text-sm text-gray-500">No stats available.</p>
          )}
        </div>
      </div>
    </div>
  );
}
