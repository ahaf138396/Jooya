import { useEffect, useState } from "react";
import { fetchSources, refreshSeeds, refreshSitemap } from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import type { SourceRead } from "../types/generated";

export default function DiscoveryPage() {
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<Record<number, string>>({});

  const load = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchSources({ page_size: 1000 });
      setSources(data.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sources");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSitemap = async (source: SourceRead) => {
    const res = await refreshSitemap(source.id);
    setStatus((s) => ({ ...s, [source.id]: `${res.operation} → ${res.status} (count: ${res.count})` }));
  };

  const handleSeeds = async (source: SourceRead) => {
    const res = await refreshSeeds(source.id);
    setStatus((s) => ({ ...s, [source.id]: `${res.operation} → ${res.status} (count: ${res.count})` }));
  };

  if (loading) return <LoadingState label="Loading discovery tools…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader title="Discovery" description="Run sitemap and seed refresh jobs." />

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3 text-left">Name</th>
                <th className="px-4 py-3 text-left">Seed URL</th>
                <th className="px-4 py-3 text-left">Active</th>
                <th className="px-4 py-3 text-left">Actions</th>
                <th className="px-4 py-3 text-left">Last action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {sources.map((source, idx) => (
                <tr key={source.id} className={idx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                  <td className="px-4 py-3 font-medium text-gray-900">{source.name}</td>
                  <td className="max-w-md truncate px-4 py-3 text-blue-700 underline decoration-blue-200 decoration-2 hover:text-blue-800">
                    <a href={source.seed_url} target="_blank" rel="noreferrer">
                      {source.seed_url}
                    </a>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-xs font-semibold ${source.is_active ? "bg-green-100 text-green-800" : "bg-gray-100 text-gray-700"}`}
                    >
                      {source.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="px-4 py-3 space-x-2">
                    <button
                      onClick={() => handleSitemap(source)}
                      className="rounded-md bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      Refresh sitemap
                    </button>
                    <button
                      onClick={() => handleSeeds(source)}
                      className="rounded-md bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                    >
                      Refresh seeds
                    </button>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">{status[source.id] ?? "-"}</td>
                </tr>
              ))}
              {sources.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-sm text-gray-500">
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
