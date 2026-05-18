import { FormEvent, useMemo, useState } from "react";
import AppLayout from "./layouts/AppLayout";
import OverviewPage from "./pages/OverviewPage";
import SourcesPage from "./pages/SourcesPage";
import SourceDetailPage from "./pages/SourceDetailPage";
import StatsPage from "./pages/StatsPage";
import DiscoveryPage from "./pages/DiscoveryPage";
import FrontierPage from "./pages/FrontierPage";
import SchedulerPage from "./pages/SchedulerPage";
import UrlInspectorPage from "./pages/UrlInspectorPage";
import HealthPage from "./pages/HealthPage";
import { getRefreshToken, login, logout } from "./api/auth";

const pages = [
  { key: "overview", label: "Overview", component: <OverviewPage />, public: false },
  { key: "sources", label: "Sources", component: null, public: false },
  { key: "source-detail", label: "Source Detail", component: null, public: false },
  { key: "stats", label: "Stats", component: <StatsPage />, public: false },
  { key: "discovery", label: "Discovery", component: <DiscoveryPage />, public: false },
  { key: "frontier", label: "Frontier", component: <FrontierPage />, public: false },
  { key: "scheduler", label: "Scheduler", component: <SchedulerPage />, public: false },
  { key: "url-inspector", label: "URL Inspector", component: <UrlInspectorPage />, public: false },
  { key: "health", label: "Health", component: <HealthPage />, public: true },
];

export default function App() {
  const [activeKey, setActiveKey] = useState<string>("health");
  const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(Boolean(getRefreshToken()));
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const activePage = useMemo(() => {
    if (activeKey === "sources") {
      return {
        key: "sources",
        label: "Sources",
        component: (
          <SourcesPage
            onViewDetails={(sourceId) => {
              setSelectedSourceId(sourceId);
              setActiveKey("source-detail");
            }}
          />
        ),
      };
    }

    if (activeKey === "source-detail") {
      return {
        key: "source-detail",
        label: "Source Detail",
        component: (
          <SourceDetailPage sourceId={selectedSourceId} onBackToSources={() => setActiveKey("sources")} />
        ),
      };
    }

    return pages.find((p) => p.key === activeKey);
  }, [activeKey, selectedSourceId]);

  const onLogin = async (event: FormEvent) => {
    event.preventDefault();
    setAuthError(null);
    try {
      await login(username, password);
      setIsAuthenticated(true);
      setPassword("");
      setActiveKey("overview");
    } catch (error) {
      setAuthError((error as Error).message || "Login failed");
    }
  };

  const onLogout = async () => {
    await logout();
    setIsAuthenticated(false);
    setActiveKey("health");
  };

  return (
    <AppLayout>
      <div className="mb-4 flex items-center justify-between">
        {!isAuthenticated ? (
          <form onSubmit={onLogin} className="flex flex-wrap items-end gap-2">
            <label className="text-sm text-slate-700">Username<input className="ml-2 rounded border px-2 py-1" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
            <label className="text-sm text-slate-700">Password<input type="password" className="ml-2 rounded border px-2 py-1" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            <button type="submit" className="rounded bg-blue-600 px-3 py-2 text-sm font-semibold text-white">Login</button>
            {authError && <span className="text-sm text-red-600">{authError}</span>}
          </form>
        ) : (
          <button type="button" onClick={onLogout} className="rounded bg-slate-700 px-3 py-2 text-sm font-semibold text-white">Logout</button>
        )}
      </div>

      <div className="mb-6 rounded-xl border border-slate-200/70 bg-white/80 p-2 shadow-sm backdrop-blur">
        <div className="flex flex-wrap gap-2">
          {pages.filter((page) => page.public || isAuthenticated).map((page) => (
            <button
              key={page.key}
              type="button"
              className={`rounded-lg border px-3 py-2 text-sm font-semibold transition ${
                page.key === activeKey
                  ? "border-blue-200 bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow"
                  : "border-slate-200 bg-white text-slate-700 hover:border-blue-200 hover:bg-blue-50/60 hover:text-blue-700"
              }`}
              onClick={() => setActiveKey(page.key)}
            >
              {page.label}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200/80 bg-white/95 p-5 shadow-md shadow-slate-200/40">
        {activePage?.component ?? <p className="text-sm text-gray-600">Select a page to view its content.</p>}
      </div>
    </AppLayout>
  );
}
