import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { createAnalysisRun, fetchAnalysisRun, fetchAnalysisRuns, fetchDemoAnalysisRun } from "../api/client";
import type { AnalysisRunRead } from "../types";
import { useI18n } from "../i18n";

type Finding = {
  code: string;
  severity: string;
  title: string;
  recommendation: string;
  url: string;
  evidence: Record<string, unknown>;
};

const findingFa: Record<string, { title: string; recommendation: string }> = {
  SEO_TITLE_MISSING: { title: "عنوان صفحه پیدا نشد", recommendation: "عنوانی کوتاه و ویژهٔ همین صفحه اضافه کنید." },
  SEO_TITLE_LENGTH: { title: "طول عنوان خارج از بازهٔ پیشنهادی است", recommendation: "عنوان را بین ۱۰ تا ۶۰ نویسه نگه دارید." },
  SEO_DESCRIPTION_MISSING: { title: "توضیح متا پیدا نشد", recommendation: "توضیح کوتاهی دربارهٔ محتوای صفحه بنویسید." },
  SEO_H1_COUNT: { title: "صفحه باید یک تیتر اصلی داشته باشد", recommendation: "یک تیتر H1 روشن و مرتبط با محتوای صفحه قرار دهید." },
  SEO_NOINDEX_PRESENT: { title: "صفحه با noindex علامت‌گذاری شده است", recommendation: "بررسی کنید که حذف این صفحه از نمایهٔ جست‌وجو عمدی باشد." },
  SEO_CANONICAL_OUT_OF_SCOPE: { title: "نشانی canonical بیرون از محدودهٔ سایت است", recommendation: "مقصد canonical را بررسی کنید." },
  CONTENT_PERSIAN_SCRIPT_LOW: { title: "نشانهٔ کمی از متن فارسی شناسایی شد", recommendation: "اگر این صفحه برای مخاطب فارسی‌زبان است، متن و زبان صفحه را بررسی کنید." },
  LINKS_NO_INTERNAL_LINKS: { title: "پیوند داخلی در صفحه پیدا نشد", recommendation: "در صورت نیاز، پیوندهای مرتبطی به صفحه‌های همین سایت اضافه کنید." },
  LINKS_NO_INBOUND_INTERNAL_LINKS: { title: "از صفحه‌های بررسی‌شده پیوندی به این صفحه نیست", recommendation: "اگر صفحه باید پیدا شود، از صفحه‌ای مرتبط به آن پیوند دهید." },
};

const severityOrder = ["critical", "high", "medium", "low", "info"];

function displayScore(value: unknown, locale: string) {
  if (typeof value !== "number") return "—";
  return `${new Intl.NumberFormat(locale === "fa" ? "fa-IR" : "en-US", { maximumFractionDigits: 1 }).format(value)}٪`;
}

function statusLabel(status: string, locale: string) {
  if (locale === "fa") {
    return ({
      QUEUED: "در صف",
      RUNNING: "در حال تحلیل",
      PARTIAL: "تحلیل با نتیجهٔ ناقص",
      COMPLETED: "کامل شد",
      FAILED: "ناموفق",
    } as Record<string, string>)[status] || status;
  }
  return status;
}

function categoryLabel(key: string, locale: string) {
  if (locale === "fa") {
    return ({ seo_basics: "اصول سئو", persian_script: "نشانهٔ متن فارسی", internal_links: "پیوندهای داخلی" } as Record<string, string>)[key] || key;
  }
  return ({ seo_basics: "SEO basics", persian_script: "Persian script", internal_links: "Internal links" } as Record<string, string>)[key] || key;
}

function severityLabel(value: string, locale: string) {
  if (locale !== "fa") return value;
  return ({ critical: "بحرانی", high: "زیاد", medium: "متوسط", low: "کم", info: "اطلاعاتی" } as Record<string, string>)[value] || value;
}

function formatDate(value: string | null | undefined, locale: string) {
  if (!value) return "—";
  return new Intl.DateTimeFormat(locale === "fa" ? "fa-IR" : "en-GB", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

export default function AnalysisPage() {
  const { locale } = useI18n();
  const fa = locale === "fa";
  const [url, setUrl] = useState("");
  const [mode, setMode] = useState<"LIVE" | "DEMO">("LIVE");
  const [run, setRun] = useState<AnalysisRunRead | null>(null);
  const [recent, setRecent] = useState<AnalysisRunRead[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [loadingRecent, setLoadingRecent] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRecent = useCallback(async () => {
    try {
      const result = await fetchAnalysisRuns(20);
      setRecent(result.items);
    } catch (reason) {
      setError((reason as Error).message || (fa ? "دریافت تحلیل‌های قبلی ممکن نشد." : "Could not load recent runs."));
    } finally {
      setLoadingRecent(false);
    }
  }, [fa]);

  useEffect(() => {
    void loadRecent();
  }, [loadRecent]);

  useEffect(() => {
    if (!run || !["QUEUED", "RUNNING"].includes(run.status)) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const latest = await fetchAnalysisRun(run.id);
        if (!active) return;
        setRun(latest);
        if (!["QUEUED", "RUNNING"].includes(latest.status)) {
          void loadRecent();
          return;
        }
      } catch (reason) {
        if (active) setError((reason as Error).message || (fa ? "به‌روزرسانی وضعیت ممکن نشد." : "Could not refresh run status."));
      }
      if (active) timer = setTimeout(poll, 1800);
    };
    timer = setTimeout(poll, 700);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [run?.id, run?.status, loadRecent, fa]);

  const onStart = async (event?: FormEvent) => {
    event?.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const created = mode === "DEMO" ? await fetchDemoAnalysisRun() : await createAnalysisRun(url.trim());
      setRun(created);
      if (mode === "LIVE") {
        setUrl("");
        void loadRecent();
      }
    } catch (reason) {
      setError((reason as Error).message || (fa ? "شروع تحلیل ممکن نشد." : "Could not start the analysis."));
    } finally {
      setSubmitting(false);
    }
  };

  const loadRun = async (runId: string) => {
    setError(null);
    try {
      setRun(await fetchAnalysisRun(runId));
    } catch (reason) {
      setError((reason as Error).message || (fa ? "دریافت نتیجه ممکن نشد." : "Could not load the run."));
    }
  };

  const scores = run?.result_snapshot.scores as {
    overall?: unknown;
    categories?: Record<string, { score?: unknown }>;
  } | undefined;
  const categories = useMemo(() => Object.entries(scores?.categories || {}), [run]);
  const findings = useMemo(() => [...((run?.result_snapshot.findings || []) as Finding[])].sort((a, b) => severityOrder.indexOf(a.severity) - severityOrder.indexOf(b.severity)), [run]);
  const pages = run?.result_snapshot.pages || [];
  const coverage = (run?.result_snapshot.coverage || {}) as Record<string, unknown>;
  const pageProgress = run ? Math.min(100, (run.attempted_count / run.max_pages) * 100) : 0;
  const strengths = categories.filter(([, value]) => Number(value.score) >= 80);

  const copy = fa ? {
    title: "تحلیل وب‌سایت",
    subtitle: "نشانی سایت را وارد کنید تا تحلیل زندهٔ حداکثر ۱۰ صفحه آغاز شود.",
    url: "نشانی وب‌سایت",
    placeholder: "https://example.ir",
    start: "شروع تحلیل",
    starting: "در حال شروع…",
    mode: "تحلیل زنده",
    chooseLive: "تحلیل زنده",
    chooseDemo: "حالت دمو",
    demoLabel: "تحلیل از پیش انجام‌شده",
    showDemo: "نمایش تحلیل از پیش انجام‌شده",
    recent: "تحلیل‌های اخیر",
    loading: "در حال دریافت…",
    noRuns: "هنوز تحلیلی ثبت نشده است.",
    progress: "پیشرفت تحلیل",
    pagesAttempted: "تلاش‌شده از ۱۰ صفحه",
    discovered: "صفحه‌های پیدا‌شده",
    successful: "موفق",
    failed: "ناموفق",
    overall: "امتیاز کل",
    coverage: "پوشش تحلیل",
    ruleCoverage: "پوشش قواعد",
    categories: "امتیاز دسته‌ها",
    findings: "یافته‌ها و پیشنهادها",
    noFindings: "یافتهٔ نیازمند اقدام ثبت نشد.",
    evidence: "شواهد",
    pages: "صفحه‌های تحلیل‌شده",
    noPages: "هنوز صفحه‌ای ثبت نشده است.",
    print: "چاپ یا ذخیره به‌شکل PDF",
    report: "گزارش تحلیل وب‌سایت",
    analyzedAt: "زمان تحلیل",
    strengths: "نقاط قوت شناسایی‌شده",
    limitations: "محدودیت‌ها",
    limitationText: "این گزارش بر پایهٔ صفحه‌های قابل‌دسترسی در یک نمونهٔ حداکثر ۱۰ صفحه‌ای تهیه شده است. امتیازها قواعد توضیح‌پذیر این نسخه‌اند و رتبهٔ موتور جست‌وجو یا کیفیت کامل وب‌سایت را نشان نمی‌دهند.",
    wordCount: "واژه‌ها",
    h1Count: "تعداد H1",
    internalLinks: "پیوند داخلی",
    analyzed: "تحلیل‌شده",
    started: "شروع",
  } : {
    title: "Website analysis",
    subtitle: "Enter a site URL to start a live analysis of up to 10 pages.",
    url: "Website URL",
    placeholder: "https://example.com",
    start: "Start analysis",
    starting: "Starting…",
    mode: "Live analysis",
    chooseLive: "Live analysis",
    chooseDemo: "Demo mode",
    demoLabel: "Precomputed analysis",
    showDemo: "Show precomputed analysis",
    recent: "Recent analyses",
    loading: "Loading…",
    noRuns: "No analyses yet.",
    progress: "Analysis progress",
    pagesAttempted: "Pages attempted out of 10",
    discovered: "Discovered",
    successful: "Successful",
    failed: "Failed",
    overall: "Overall score",
    coverage: "Analysis coverage",
    ruleCoverage: "Rule coverage",
    categories: "Category scores",
    findings: "Findings and recommendations",
    noFindings: "No actionable findings were recorded.",
    evidence: "Evidence",
    pages: "Analyzed pages",
    noPages: "No pages recorded yet.",
    print: "Print or save as PDF",
    report: "Website analysis report",
    analyzedAt: "Analysis date",
    strengths: "Identified strengths",
    limitations: "Limitations",
    limitationText: "This report covers accessible pages from a sample of at most 10 pages. Scores are explainable rules for this version; they are not search rankings or a complete measure of website quality.",
    wordCount: "Words",
    h1Count: "H1 count",
    internalLinks: "Internal links",
    analyzed: "Analyzed",
    started: "Started",
  };

  return (
    <div className="space-y-6" dir={fa ? "rtl" : "ltr"}>
      <section className="no-print rounded-2xl border border-slate-200 bg-gradient-to-br from-white to-blue-50 p-6 shadow-sm">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">{copy.title}</h1>
            <p className="mt-1 text-sm text-slate-600">{copy.subtitle}</p>
          </div>
          <div className="flex rounded-xl border border-slate-200 bg-white p-1" role="group" aria-label={fa ? "نوع تحلیل" : "Analysis mode"}>
            <button type="button" aria-pressed={mode === "LIVE"} onClick={() => setMode("LIVE")} className={`rounded-lg px-3 py-2 text-xs font-semibold ${mode === "LIVE" ? "bg-blue-700 text-white" : "text-slate-600 hover:bg-slate-100"}`}>{copy.chooseLive}</button>
            <button type="button" aria-pressed={mode === "DEMO"} onClick={() => setMode("DEMO")} className={`rounded-lg px-3 py-2 text-xs font-semibold ${mode === "DEMO" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"}`}>{copy.chooseDemo}</button>
          </div>
        </div>
        {mode === "LIVE" ? <form onSubmit={onStart} className="flex flex-col gap-3 sm:flex-row">
          <label className="sr-only" htmlFor="analysis-url">{copy.url}</label>
          <input id="analysis-url" type="url" required maxLength={2048} value={url} onChange={(event) => setUrl(event.target.value)} placeholder={copy.placeholder} autoComplete="url" dir="ltr" className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-4 py-3 text-left shadow-inner outline-none transition focus:border-blue-500 focus:ring-4 focus:ring-blue-100" />
          <button type="submit" disabled={submitting || !url.trim()} className="rounded-xl bg-blue-700 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50">
            {submitting ? copy.starting : copy.start}
          </button>
        </form> : <button type="button" onClick={() => void onStart()} disabled={submitting} className="rounded-xl bg-indigo-700 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-indigo-800 disabled:cursor-not-allowed disabled:opacity-50">{submitting ? copy.starting : copy.showDemo}</button>}
        {error && <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      </section>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
        <main className="min-w-0 space-y-6">
          {run ? (
            <section id="analysis-report" className="analysis-report space-y-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4">
                <div className="min-w-0">
                  <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">{run.mode === "DEMO" ? copy.demoLabel : copy.mode}</p>
                  <h2 className="mt-1 break-all text-xl font-bold text-slate-900" dir="ltr">{run.normalized_url}</h2>
                  <p className="mt-2 text-sm text-slate-500">{copy.analyzedAt}: {formatDate(run.completed_at || run.started_at, locale)}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`rounded-full px-3 py-1 text-sm font-semibold ${run.status === "FAILED" ? "bg-red-100 text-red-800" : run.status === "PARTIAL" ? "bg-amber-100 text-amber-800" : ["QUEUED", "RUNNING"].includes(run.status) ? "bg-blue-100 text-blue-800" : "bg-emerald-100 text-emerald-800"}`} aria-live="polite">{statusLabel(run.status, locale)}</span>
                  <button type="button" onClick={() => window.print()} className="no-print rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" disabled={run.status === "QUEUED" || run.status === "RUNNING"}>
                    {copy.print}
                  </button>
                </div>
              </div>

              <section aria-label={copy.progress}>
                <div className="mb-2 flex justify-between text-sm font-semibold text-slate-700"><span>{copy.progress}</span><span>{run.attempted_count}/{run.max_pages}</span></div>
                <div className="h-3 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label={copy.pagesAttempted} aria-valuemin={0} aria-valuemax={run.max_pages} aria-valuenow={run.attempted_count}>
                  <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${pageProgress}%` }} />
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <Metric label={copy.pagesAttempted} value={`${run.attempted_count}/${run.max_pages}`} />
                  <Metric label={copy.discovered} value={run.discovered_count} />
                  <Metric label={copy.successful} value={run.successful_count} />
                  <Metric label={copy.failed} value={run.failed_count} />
                </div>
              </section>

              {(run.status === "PARTIAL" || run.status === "FAILED") && run.error_summary && <p role="status" className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">{run.error_summary}</p>}

              <div className="grid gap-4 md:grid-cols-2">
                <article className="rounded-xl bg-slate-50 p-4">
                  <p className="text-sm font-semibold text-slate-600">{copy.overall}</p>
                  <p className="mt-1 text-4xl font-black text-slate-900">{displayScore(scores?.overall, locale)}</p>
                  <p className="mt-2 text-sm text-slate-500">{copy.coverage}: {displayScore(coverage.page_coverage_percent, locale)}</p>
                  <p className="text-sm text-slate-500">{copy.ruleCoverage}: {displayScore(coverage.rule_coverage_percent, locale)}</p>
                </article>
                <article className="rounded-xl bg-slate-50 p-4">
                  <h3 className="text-sm font-semibold text-slate-700">{copy.categories}</h3>
                  <div className="mt-3 space-y-3">
                    {categories.map(([key, value]) => <div key={key}>
                      <div className="mb-1 flex justify-between gap-3 text-sm"><span>{categoryLabel(key, locale)}</span><strong>{displayScore(value.score, locale)}</strong></div>
                      <div className="h-2 rounded-full bg-slate-200"><div className="h-2 rounded-full bg-indigo-600" style={{ width: `${typeof value.score === "number" ? value.score : 0}%` }} /></div>
                    </div>)}
                  </div>
                </article>
              </div>

              <section>
                <h3 className="mb-3 text-lg font-bold text-slate-900">{copy.findings} <span className="text-sm font-medium text-slate-500">({findings.length})</span></h3>
                {findings.length ? <div className="space-y-3">{findings.map((item, index) => {
                  const localized = findingFa[item.code];
                  return <article key={`${item.code}-${item.url}-${index}`} className="break-inside-avoid rounded-xl border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h4 className="font-bold text-slate-900">{fa && localized ? localized.title : item.title}</h4>
                      <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{severityLabel(item.severity, locale)}</span>
                    </div>
                    <p className="mt-2 text-sm text-slate-700">{fa && localized ? localized.recommendation : item.recommendation}</p>
                    <a className="mt-2 inline-block break-all text-xs text-blue-700" href={item.url} dir="ltr">{item.url}</a>
                    <details className="no-print mt-2 text-sm text-slate-600"><summary className="cursor-pointer font-semibold">{copy.evidence}</summary><pre className="mt-2 overflow-auto rounded bg-slate-50 p-2 text-xs" dir="ltr">{JSON.stringify(item.evidence, null, 2)}</pre></details>
                    <div className="evidence-print mt-2 text-xs text-slate-600">{copy.evidence}: {JSON.stringify(item.evidence)}</div>
                  </article>;
                })}</div> : <p className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800">{copy.noFindings}</p>}
              </section>

              {strengths.length > 0 && <section>
                <h3 className="mb-2 text-lg font-bold text-slate-900">{copy.strengths}</h3>
                <ul className="list-inside list-disc rounded-xl bg-emerald-50 p-4 text-sm text-emerald-900">{strengths.map(([key, value]) => <li key={key}>{categoryLabel(key, locale)} — {displayScore(value.score, locale)}</li>)}</ul>
              </section>}

              <section>
                <h3 className="mb-3 text-lg font-bold text-slate-900">{copy.pages} ({run.successful_count})</h3>
                {pages.length ? <div className="space-y-2">{pages.map((item, index) => <details key={`${item.url}-${index}`} className="break-inside-avoid rounded-xl border border-slate-200 p-4">
                  <summary className="cursor-pointer font-semibold text-slate-800"><span className="me-2 rounded bg-slate-100 px-2 py-0.5 text-xs">{statusLabel(item.status, locale)}</span>{item.title || item.url}</summary>
                  <a className="mt-2 block break-all text-sm text-blue-700" href={item.final_url || item.url} dir="ltr">{item.final_url || item.url}</a>
                  <div className="mt-2 grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
                    <span>{copy.wordCount}: {item.word_count}</span><span>{copy.h1Count}: {item.h1_count}</span><span>{copy.internalLinks}: {item.internal_link_count} / {item.inbound_internal_link_count}</span><span>{fa ? "کد پاسخ" : "HTTP status"}: {item.http_status ?? "—"}</span>
                    <span>{fa ? "زبان صفحه" : "Page language"}: {item.html_lang || "—"}</span><span>{fa ? "نشانی canonical" : "Canonical URL"}: {item.canonical_url || "—"}</span>
                  </div>
                  {!!item.headings?.length && <p className="mt-2 text-sm text-slate-700">{fa ? "تیترها" : "Headings"}: {item.headings.join(" · ")}</p>}
                  {item.error && <p className="mt-2 text-sm text-red-700">{item.error}</p>}
                  {item.description && <p className="mt-2 text-sm text-slate-700">{item.description}</p>}
                </details>)}</div> : <p className="text-sm text-slate-500">{copy.noPages}</p>}
              </section>

              <footer className="break-inside-avoid border-t border-slate-200 pt-4 text-xs leading-6 text-slate-600">
                <h3 className="mb-1 text-sm font-bold text-slate-800">{copy.limitations}</h3>
                <p>{copy.limitationText}</p>
                <p>{fa ? "نسخهٔ قواعد امتیازدهی" : "Scoring rules version"}: {run.scoring_version}</p>
              </footer>
            </section>
          ) : <section className="no-print rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">{fa ? "برای دیدن نتیجه، یک تحلیل تازه شروع کنید یا از فهرست کناری تحلیلی را انتخاب کنید." : "Start an analysis or select a previous run from the list."}</section>}
        </main>

        <aside className="no-print rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="text-lg font-bold text-slate-900">{copy.recent}</h2>
          {loadingRecent ? <p className="mt-4 text-sm text-slate-500">{copy.loading}</p> : recent.length ? <ul className="mt-3 space-y-2">{recent.map((item) => <li key={item.id}>
            <button type="button" onClick={() => void loadRun(item.id)} className={`w-full rounded-xl border p-3 text-start transition hover:border-blue-300 hover:bg-blue-50 ${run?.id === item.id ? "border-blue-300 bg-blue-50" : "border-slate-200"}`}>
              <span className="block truncate text-sm font-semibold text-slate-800" dir="ltr">{item.normalized_url}</span>
              <span className="mt-1 block text-xs text-slate-500">{statusLabel(item.status, locale)} · {item.successful_count}/{item.max_pages}</span>
              <span className="mt-1 block text-xs text-slate-400">{formatDate(item.completed_at || item.started_at, locale)}</span>
            </button>
          </li>)}</ul> : <p className="mt-4 text-sm text-slate-500">{copy.noRuns}</p>}
        </aside>
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return <div className="rounded-xl border border-slate-200 bg-white px-3 py-2"><p className="text-xs text-slate-500">{label}</p><p className="mt-0.5 text-lg font-bold text-slate-900">{value}</p></div>;
}
