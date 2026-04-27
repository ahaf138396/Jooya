import { useState } from "react";
import { healthz, readyz } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { isHealthyHealthz, isReadyReadyz } from "../utils/healthStatus";

export default function HealthPage() {
  const [health, setHealth] = useState<string | null>(null);
  const [ready, setReady] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastCheck, setLastCheck] = useState<string | null>(null);

  const check = async () => {
    try {
      setChecking(true);
      setError(null);
      const [h, r] = await Promise.all([healthz(), readyz()]);
      setHealth(h.status);
      setReady(r.status);
      setLastCheck(new Date().toLocaleTimeString());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed");
    } finally {
      setChecking(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Health" description="Service health and readiness." />
      <div className="flex items-center gap-3">
        <button
          onClick={check}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          disabled={checking}
        >
          {checking ? "Checking…" : "Re-check"}
        </button>
        {lastCheck && <p className="text-sm text-gray-500">Last check: {lastCheck}</p>}
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      <div className="grid gap-4 md:grid-cols-2">
        <div className={`rounded-lg border ${isHealthyHealthz(health) ? "border-green-200 bg-green-50" : "border-red-200 bg-red-50"} p-4 shadow-sm`}>
          <h3 className="text-base font-semibold text-gray-900">Health</h3>
          <p className="mt-2 text-sm font-medium text-gray-800">{health === null ? "Unknown" : health}</p>
        </div>
        <div className={`rounded-lg border ${isReadyReadyz(ready) ? "border-green-200 bg-green-50" : "border-red-200 bg-red-50"} p-4 shadow-sm`}>
          <h3 className="text-base font-semibold text-gray-900">Readiness</h3>
          <p className="mt-2 text-sm font-medium text-gray-800">{ready === null ? "Unknown" : ready}</p>
        </div>
      </div>
    </div>
  );
}
