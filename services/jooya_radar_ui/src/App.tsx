import { FormEvent, useEffect, useMemo, useState } from "react";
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
import AnalysisPage from "./pages/AnalysisPage";
import { changePassword, getRefreshToken, isPasswordChangeRequired, login, logout, refreshAccessToken, subscribeToAuthState } from "./api/auth";
import { useI18n } from "./i18n";

const pageDefs = ["analysis", "overview", "sources", "source-detail", "stats", "discovery", "frontier", "scheduler", "url-inspector", "health"] as const;

export default function App() {
  const { t, locale } = useI18n();
  const [activeKey, setActiveKey] = useState<(typeof pageDefs)[number]>("health");
  const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [mustChangePassword, setMustChangePassword] = useState<boolean>(false);
  const [isAuthReady, setIsAuthReady] = useState<boolean>(!getRefreshToken());
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [passwordChangedNotice, setPasswordChangedNotice] = useState<string | null>(null);

  const pages = useMemo(
    () => [
      { key: "analysis", label: t("analysis"), component: <AnalysisPage />, public: false },
      { key: "overview", label: t("overview"), component: <OverviewPage />, public: false },
      { key: "sources", label: t("sources"), component: null, public: false },
      { key: "source-detail", label: t("sourceDetail"), component: null, public: false },
      { key: "stats", label: t("stats"), component: <StatsPage />, public: false },
      { key: "discovery", label: t("discovery"), component: <DiscoveryPage />, public: false },
      { key: "frontier", label: t("frontier"), component: <FrontierPage />, public: false },
      { key: "scheduler", label: t("scheduler"), component: <SchedulerPage />, public: false },
      { key: "url-inspector", label: t("urlInspector"), component: <UrlInspectorPage />, public: false },
      { key: "health", label: t("health"), component: <HealthPage canCheckReadiness={isAuthenticated} />, public: true },
    ],
    [isAuthenticated, t]
  );

  useEffect(() => {
    let isMounted = true;
    const unsubscribe = subscribeToAuthState((nextIsAuthenticated) => {
      setIsAuthenticated(nextIsAuthenticated);
      if (!nextIsAuthenticated) {
        setActiveKey("health");
      }
    });

    const restoreSession = async () => {
      const refreshToken = getRefreshToken();
      if (!refreshToken) {
        setIsAuthReady(true);
        return;
      }

      const accessToken = await refreshAccessToken();
      if (!isMounted) return;
      setIsAuthenticated(Boolean(accessToken));
      setMustChangePassword(Boolean(accessToken && isPasswordChangeRequired()));
      setIsAuthReady(true);
    };

    void restoreSession();

    return () => {
      isMounted = false;
      unsubscribe();
    };
  }, []);

  const activePage = useMemo(() => {
    if (activeKey === "sources") {
      return {
        key: "sources",
        label: t("sources"),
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
        label: t("sourceDetail"),
        component: <SourceDetailPage sourceId={selectedSourceId} onBackToSources={() => setActiveKey("sources")} />,
      };
    }

    return pages.find((p) => p.key === activeKey);
  }, [activeKey, selectedSourceId, pages, t]);

  const onLogin = async (event: FormEvent) => {
    event.preventDefault();
    setAuthError(null);
    setPasswordChangedNotice(null);
    try {
      const pair = await login(username, password);
      setIsAuthenticated(true);
      setMustChangePassword(pair.must_change_password);
      if (pair.must_change_password) setCurrentPassword(password);
      setPassword("");
      setActiveKey(pair.must_change_password ? "health" : "overview");
    } catch (error) {
      setAuthError((error as Error).message || t("loginFailed"));
    }
  };

  const onChangePassword = async (event: FormEvent) => {
    event.preventDefault();
    setAuthError(null);
    try {
      await changePassword(currentPassword, newPassword);
      setPasswordChangedNotice(t("passwordChangeSuccess"));
      setMustChangePassword(false);
      setCurrentPassword("");
      setNewPassword("");
      await logout();
    } catch (error) {
      setAuthError((error as Error).message || t("passwordChangeFailed"));
    }
  };

  const onLogout = async () => {
    await logout();
    setIsAuthenticated(false);
    setActiveKey("health");
  };

  return (
    <AppLayout>
      {!isAuthenticated ? (
      <section className="no-print mb-6 rounded-2xl border border-blue-100 bg-gradient-to-br from-white to-blue-50 p-5 shadow-sm">
          {!isAuthReady ? (
            <p className="text-sm font-medium text-slate-600">{t("restoringSession")}</p>
          ) : (
            <>
              <div className="mb-4">
                <h3 className="text-lg font-semibold text-slate-900">{t("loginTitle")}</h3>
                <p className="text-sm text-slate-600">{t("loginHint")}</p>
              </div>
              <form onSubmit={onLogin} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
                <label className="text-sm font-medium text-slate-700">{t("username")}<input className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 shadow-inner" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
                <label className="text-sm font-medium text-slate-700">{t("password")}<input type="password" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 shadow-inner" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
                <button type="submit" className="rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow">{t("login")}</button>
              </form>
              {authError && <p className="mt-2 text-sm text-red-600">{authError}</p>}
              {passwordChangedNotice && <p className="mt-2 text-sm text-emerald-700">{passwordChangedNotice}</p>}
            </>
          )}
        </section>
      ) : mustChangePassword ? (
        <section className="no-print mb-6 rounded-2xl border border-amber-200 bg-amber-50 p-5 shadow-sm">
          <div className="mb-4">
            <h3 className="text-lg font-semibold text-slate-900">{t("passwordChangeTitle")}</h3>
            <p className="text-sm text-slate-600">{t("passwordChangeHint")}</p>
          </div>
          <form onSubmit={onChangePassword} className="grid gap-3 md:grid-cols-[1fr_1fr_auto] md:items-end">
            <label className="text-sm font-medium text-slate-700">{t("currentPassword")}<input type="password" autoComplete="current-password" required className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 shadow-inner" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} /></label>
            <label className="text-sm font-medium text-slate-700">{t("newPassword")}<input type="password" autoComplete="new-password" required minLength={8} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 shadow-inner" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} /></label>
            <button type="submit" className="rounded-lg bg-amber-600 px-4 py-2.5 text-sm font-semibold text-white shadow">{t("changePassword")}</button>
          </form>
          {authError && <p className="mt-2 text-sm text-red-600">{authError}</p>}
        </section>
      ) : (
      <div className="no-print mb-4 flex justify-end">
          <button type="button" onClick={onLogout} className="rounded-lg bg-slate-700 px-4 py-2 text-sm font-semibold text-white">{t("logout")}</button>
        </div>
      )}

      <div className="no-print mb-6 rounded-xl border border-slate-200/70 bg-white/80 p-2 shadow-sm backdrop-blur">
        <div className="flex flex-wrap gap-2" dir={locale === "fa" ? "rtl" : "ltr"}>
          {pages.filter((page) => page.public || (isAuthenticated && !mustChangePassword)).map((page) => (
            <button key={page.key} type="button" className={`rounded-lg border px-3 py-2 text-sm font-semibold transition ${page.key === activeKey ? "border-blue-200 bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow" : "border-slate-200 bg-white text-slate-700 hover:border-blue-200 hover:bg-blue-50/60 hover:text-blue-700"}`} onClick={() => setActiveKey(page.key as (typeof pageDefs)[number])}>
              {page.label}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-slate-200/80 bg-white/95 p-5 shadow-md shadow-slate-200/40">
        {activePage?.component ?? <p className="text-sm text-gray-600">{t("selectPage")}</p>}
      </div>
    </AppLayout>
  );
}
