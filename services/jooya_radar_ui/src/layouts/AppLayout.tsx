import type { ReactNode } from "react";
import { useI18n } from "../i18n";

interface AppLayoutProps {
  children: ReactNode;
}

export function AppLayout({ children }: AppLayoutProps) {
  const { t, locale, setLocale } = useI18n();
  const navItems = [
    { label: t("overview"), href: "/overview" },
    { label: t("sources"), href: "/sources" },
    { label: t("frontier"), href: "/frontier" },
    { label: t("stats"), href: "/stats" },
    { label: t("scheduler"), href: "/scheduler" },
    { label: t("discovery"), href: "/discovery" },
    { label: t("urlInspector"), href: "/url-inspector" },
    { label: t("health"), href: "/health" },
  ];

  return (
    <div className="flex min-h-screen bg-slate-100/70 bg-[radial-gradient(circle_at_top_left,_rgba(59,130,246,0.16),_transparent_42%),radial-gradient(circle_at_bottom_right,_rgba(14,165,233,0.14),_transparent_46%)]" dir={locale === "fa" ? "rtl" : "ltr"}>
      <aside className="sticky top-0 hidden h-screen w-72 flex-shrink-0 border-r border-slate-200/70 bg-white/90 px-5 py-7 shadow-lg shadow-slate-200/50 backdrop-blur md:block">
        <div className="mb-8">
          <h1 className="text-lg font-semibold text-slate-900">{t("appTitle")}</h1>
          <p className="text-xs font-medium text-slate-500">{t("appSubtitle")}</p>
        </div>
        <nav className="space-y-1.5">
          {navItems.map((item) => (
            <a key={item.href} href={item.href} className="group flex items-center justify-between rounded-lg border border-transparent px-3 py-2.5 text-sm font-medium text-slate-700 transition hover:border-blue-100 hover:bg-blue-50/70 hover:text-blue-700">
              <span>{item.label}</span>
              <span className="text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-blue-500">→</span>
            </a>
          ))}
        </nav>
      </aside>
      <main className="flex-1">
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200/70 bg-white/85 px-6 py-4 shadow-sm backdrop-blur">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-500">{t("admin")}</p>
            <h2 className="text-xl font-semibold text-slate-900">{t("headerTitle")}</h2>
          </div>
          <div className="flex items-center gap-3">
            <select className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-semibold text-slate-700" value={locale} onChange={(e) => setLocale(e.target.value as "fa" | "en")}>
              <option value="fa">فارسی</option>
              <option value="en">English</option>
            </select>
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">{t("online")}</span>
          </div>
        </header>
        <div className="p-6">
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </div>
      </main>
    </div>
  );
}

export default AppLayout;
