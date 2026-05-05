import { useMemo, useState } from "react";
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

const pages = [
  { key: "overview", label: "Overview", component: <OverviewPage /> },
  { key: "sources", label: "Sources", component: null },
  { key: "source-detail", label: "Source Detail", component: null },
  { key: "stats", label: "Stats", component: <StatsPage /> },
  { key: "discovery", label: "Discovery", component: <DiscoveryPage /> },
  { key: "frontier", label: "Frontier", component: <FrontierPage /> },
  { key: "scheduler", label: "Scheduler", component: <SchedulerPage /> },
  { key: "url-inspector", label: "URL Inspector", component: <UrlInspectorPage /> },
  { key: "health", label: "Health", component: <HealthPage /> },
];

export default function App() {
  const [activeKey, setActiveKey] = useState<string>(pages[0].key);
  const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null);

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

  return (
    <AppLayout>
      <div className="mb-6 rounded-xl border border-slate-200/70 bg-white/80 p-2 shadow-sm backdrop-blur">
        <div className="flex flex-wrap gap-2">
        {pages.map((page) => (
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
