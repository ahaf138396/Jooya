import { useState } from "react";
import { validateUrl } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import type { ValidationResponse } from "../types/generated";

export default function UrlInspectorPage() {
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<ValidationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await validateUrl({ url });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="URL Inspector" description="Validate URLs against discovery rules." />

      <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row">
          <input
            type="url"
            placeholder="https://example.com/page"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
          />
          <button
            onClick={handleSubmit}
            disabled={!url || loading}
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Validating…" : "Validate"}
          </button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </div>

      {result && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <h3 className="text-base font-semibold text-gray-900">Validation result</h3>
          <dl className="mt-3 grid grid-cols-1 gap-3 text-sm text-gray-700 md:grid-cols-2">
            <div>
              <dt className="text-gray-500">Host</dt>
              <dd className="font-medium">{result.host}</dd>
            </div>
            <div>
              <dt className="text-gray-500">Robots allowed</dt>
              <dd className="font-medium">{result.robots_allowed ? "Yes" : "No"}</dd>
            </div>
            <div>
              <dt className="text-gray-500">Normalized URL</dt>
              <dd className="font-medium">{result.normalized_url}</dd>
            </div>
            <div>
              <dt className="text-gray-500">Matched source</dt>
              <dd className="font-medium">{result.source_id ?? "None"}</dd>
            </div>
          </dl>
          {result.source_id && (
            <a href={`/sources/${result.source_id}`} className="mt-3 inline-flex text-sm font-semibold text-blue-700">
              Open source detail
            </a>
          )}
        </div>
      )}
    </div>
  );
}
