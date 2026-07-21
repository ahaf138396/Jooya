import { useEffect, useState } from "react";
import { healthz, readyz } from "../api/client";
import { PageHeader } from "../components/PageHeader";
import { isHealthyHealthz, isReadyReadyz } from "../utils/healthStatus";

interface HealthPageProps {
  canCheckReadiness?: boolean;
}

export default function HealthPage({ canCheckReadiness = false }: HealthPageProps) {
  const [health, setHealth] = useState<string | null>(null);
  const [ready, setReady] = useState<string | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [readyError, setReadyError] = useState<string | null>(null);
  const [hasData, setHasData] = useState(false);
  const [lastCheck, setLastCheck] = useState<string | null>(null);

  const check = async (isInitial = false) => {
    try {
      if (isInitial) {
        setInitialLoading(true);
      } else {
        setChecking(true);
      }
      setError(null);
      setReadyError(null);
      const h = await healthz();
      setHealth(h.status);
      setHasData(true);

      if (canCheckReadiness) {
        try {
          const r = await readyz();
          setReady(r.status);
        } catch (err) {
          setReady(null);
          setReadyError(err instanceof Error ? err.message : "Readiness check failed");
        }
      } else {
        setReady(null);
        setReadyError("Sign in to view readiness.");
      }

      setLastCheck(new Date().toLocaleTimeString());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed");
    } finally {
      if (isInitial) {
        setInitialLoading(false);
      } else {
        setChecking(false);
      }
    }
  };

  useEffect(() => {
    void check(true);
  }, [canCheckReadiness]);

  return (
    <div className="space-y-6">
      <PageHeader title="Health" description="Service health and readiness." />
      <div className="flex items-center gap-3">
        <button
          onClick={() => {
            void check(false);
          }}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
          disabled={checking}
        >
          {checking ? "Checking…" : "Re-check"}
        </button>
        {lastCheck && <p className="text-sm text-gray-500">Last check: {lastCheck}</p>}
      </div>
      {error && <p className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {initialLoading ? (
        <p className="text-sm text-gray-500">در حال انجام health check اولیه…</p>
      ) : !hasData ? (
        <p className="rounded-md border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-600">
          هنوز health check انجام نشده
        </p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
        <div className={`rounded-lg border ${isHealthyHealthz(health) ? "border-green-200 bg-green-50" : "border-red-200 bg-red-50"} p-4 shadow-sm`}>
          <h3 className="text-base font-semibold text-gray-900">Health</h3>
          <p className="mt-2 text-sm font-medium text-gray-800">{health === null ? "Unknown" : health}</p>
        </div>
        <div className={`rounded-lg border ${isReadyReadyz(ready) ? "border-green-200 bg-green-50" : "border-red-200 bg-red-50"} p-4 shadow-sm`}>
          <h3 className="text-base font-semibold text-gray-900">Readiness</h3>
          <p className="mt-2 text-sm font-medium text-gray-800">{ready === null ? "Unknown" : ready}</p>
          {readyError && <p className="mt-2 text-xs font-medium text-red-700">{readyError}</p>}
        </div>
        </div>
      )}
    </div>
  );
}
