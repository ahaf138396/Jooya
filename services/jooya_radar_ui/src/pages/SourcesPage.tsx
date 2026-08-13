import { useEffect, useMemo, useState } from "react";
import {
  createSource,
  disableSource,
  enableSource,
  fetchSources,
  rescheduleSeeds,
  updateSource,
} from "../api/client";
import { ErrorState } from "../components/ErrorState";
import { LoadingState } from "../components/LoadingState";
import { PageHeader } from "../components/PageHeader";
import { PaginationControls } from "../components/PaginationControls";
import type { SourceCreate, SourceKind, SourceRead, SourceUpdate } from "../types/generated";
import { resolveNextSort, sortSourcesStable, type SortDirection, type SortKey } from "./sourcesSorting";

const pageSizeOptions = [10, 25, 50];
const kindBadge: Record<SourceKind, string> = {
  WEBSITE: "bg-blue-100 text-blue-800",
  RSS: "bg-amber-100 text-amber-800",
  API: "bg-purple-100 text-purple-800",
};

const dateFormatter = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

const emptyForm: SourceCreate = {
  name: "",
  kind: "WEBSITE",
  seed_url: "",
  sitemap_url: "",
  language: "",
  category: "",
  priority: 0,
  crawl_policy: null,
};

interface Props {
  onViewDetails?: (sourceId: number) => void;
}

export default function SourcesPage({ onViewDetails }: Props) {
  const [sources, setSources] = useState<SourceRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [kindFilter, setKindFilter] = useState<SourceKind | "all">("all");
  const [activeFilter, setActiveFilter] = useState<"all" | "active" | "inactive">("all");
  const [sortKey, setSortKey] = useState<SortKey>("created_at");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");
  const [pageSize, setPageSize] = useState(pageSizeOptions[0]);
  const [page, setPage] = useState(1);

  const [isModalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SourceRead | null>(null);
  const [formState, setFormState] = useState<SourceCreate>(emptyForm);
  const [policyText, setPolicyText] = useState("");
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busySourceId, setBusySourceId] = useState<number | null>(null);

  const fetchData = async () => {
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
    fetchData();
  }, []);

  useEffect(() => setPage(1), [search, kindFilter, activeFilter, pageSize]);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    return sources.filter((s) => {
      const matchesSearch = term
        ? s.name.toLowerCase().includes(term) || s.seed_url.toLowerCase().includes(term)
        : true;
      const matchesKind = kindFilter === "all" || s.kind === kindFilter;
      const matchesActive =
        activeFilter === "all" || (activeFilter === "active" ? s.is_active : !s.is_active);
      return matchesSearch && matchesKind && matchesActive;
    });
  }, [sources, search, kindFilter, activeFilter]);

  const sorted = useMemo(() => sortSourcesStable(filtered, sortKey, sortDirection), [filtered, sortDirection, sortKey]);

  const totalPages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const pageSafe = Math.min(page, totalPages);
  const pageItems = sorted.slice((pageSafe - 1) * pageSize, pageSafe * pageSize);

  const openCreate = () => {
    setEditing(null);
    setFormState(emptyForm);
    setPolicyText("");
    setModalOpen(true);
  };

  const openEdit = (source: SourceRead) => {
    setEditing(source);
    setFormState({
      name: source.name,
      kind: source.kind,
      seed_url: source.seed_url,
      sitemap_url: source.sitemap_url ?? "",
      language: source.language ?? "",
      category: source.category ?? "",
      priority: source.priority,
      crawl_policy: source.crawl_policy ?? null,
    });
    setPolicyText(source.crawl_policy ? JSON.stringify(source.crawl_policy, null, 2) : "");
    setModalOpen(true);
  };

  const closeModal = () => {
    setModalOpen(false);
    setEditing(null);
    setFormState(emptyForm);
    setPolicyText("");
  };

  const handleSubmit = async () => {
    try {
      setActionError(null);
      const parsedPolicy = policyText ? JSON.parse(policyText) : null;
      if (editing) {
        const payload: SourceUpdate = {
          name: formState.name || null,
          sitemap_url: formState.sitemap_url || null,
          language: formState.language || null,
          category: formState.category || null,
          priority: formState.priority,
          crawl_policy: parsedPolicy,
        };
        await updateSource(editing.id, payload);
        setActionMessage("Source updated successfully");
      } else {
        const payload: SourceCreate = {
          ...formState,
          sitemap_url: formState.sitemap_url || null,
          language: formState.language || null,
          category: formState.category || null,
          crawl_policy: parsedPolicy,
        };
        await createSource(payload);
        setActionMessage("Source created successfully");
      }
      await fetchData();
      closeModal();
    } catch (err) {
      setActionMessage(null);
      setActionError(err instanceof Error ? err.message : "Operation failed");
    }
  };

  const toggleActive = async (source: SourceRead) => {
    try {
      setBusySourceId(source.id);
      setActionError(null);
      if (source.is_active) await disableSource(source.id);
      else await enableSource(source.id);
      setActionMessage(`${source.name} ${source.is_active ? "disabled" : "enabled"} successfully`);
      await fetchData();
    } catch (err) {
      setActionMessage(null);
      setActionError(err instanceof Error ? err.message : "Failed to update source status");
    } finally {
      setBusySourceId(null);
    }
  };

  const handleReschedule = async (source: SourceRead) => {
    try {
      setBusySourceId(source.id);
      setActionError(null);
      const res = await rescheduleSeeds(source.id);
      setActionMessage(`${res.operation} → ${res.status} (count: ${res.count}) for ${source.name}`);
    } catch (err) {
      setActionMessage(null);
      setActionError(err instanceof Error ? err.message : "Failed to reschedule source");
    } finally {
      setBusySourceId(null);
    }
  };

  const sortIndicator = (key: SortKey) => (sortKey === key ? (sortDirection === "asc" ? "↑" : "↓") : "");

  const handleSortChange = (clickedKey: SortKey) => {
    const next = resolveNextSort(sortKey, sortDirection, clickedKey);
    setSortKey(next.key);
    setSortDirection(next.direction);
  };

  if (loading) return <LoadingState label="Loading sources…" />;
  if (error) return <ErrorState message={error} onRetry={fetchData} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sources"
        description="Manage sources, filters, and scheduling for the radar."
        actions={
          <button
            onClick={openCreate}
            className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700"
          >
            Create Source
          </button>
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <input
          type="search"
          placeholder="Search name or seed URL"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500 md:w-64"
        />
        <select
          value={kindFilter}
          onChange={(e) => setKindFilter(e.target.value as SourceKind | "all")}
          className="rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
        >
          <option value="all">All kinds</option>
          <option value="WEBSITE">WEBSITE</option>
          <option value="RSS">RSS</option>
          <option value="API">API</option>
        </select>
        <select
          value={activeFilter}
          onChange={(e) => setActiveFilter(e.target.value as "all" | "active" | "inactive")}
          className="rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
        >
          <option value="all">All statuses</option>
          <option value="active">Active only</option>
          <option value="inactive">Inactive only</option>
        </select>
        {actionMessage && <p className="text-sm text-green-700">{actionMessage}</p>}
        {actionError && <p className="text-sm text-red-700">{actionError}</p>}
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200 text-sm">
            <thead className="bg-gray-50 text-xs uppercase text-gray-500">
              <tr>
                <th className="px-4 py-3 text-left">ID</th>
                <th className="px-4 py-3 text-left cursor-pointer" onClick={() => handleSortChange("name")}>
                  Name {sortIndicator("name")}
                </th>
                <th className="px-4 py-3 text-left cursor-pointer" onClick={() => handleSortChange("kind")}>
                  Kind {sortIndicator("kind")}
                </th>
                <th className="px-4 py-3 text-left">Seed URL</th>
                <th className="px-4 py-3 text-left cursor-pointer" onClick={() => handleSortChange("priority")}>
                  Priority {sortIndicator("priority")}
                </th>
                <th className="px-4 py-3 text-left">Active</th>
                <th className="px-4 py-3 text-left cursor-pointer" onClick={() => handleSortChange("created_at")}>
                  Created {sortIndicator("created_at")}
                </th>
                <th className="px-4 py-3 text-left cursor-pointer" onClick={() => handleSortChange("updated_at")}>
                  Updated {sortIndicator("updated_at")}
                </th>
                <th className="px-4 py-3 text-left">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {pageItems.map((source, idx) => (
                <tr key={source.id} className={idx % 2 === 0 ? "bg-white" : "bg-gray-50/50"}>
                  <td className="px-4 py-3 font-mono text-xs text-gray-600">{source.id}</td>
                  <td className="px-4 py-3 font-medium text-gray-900">{source.name}</td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-1 text-xs font-semibold ${kindBadge[source.kind]}`}>{source.kind}</span>
                  </td>
                  <td className="max-w-md truncate px-4 py-3 text-blue-700 underline decoration-blue-200 decoration-2 hover:text-blue-800">
                    <a href={source.seed_url} target="_blank" rel="noreferrer">
                      {source.seed_url}
                    </a>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{source.priority}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-xs font-semibold ${source.is_active ? "bg-green-100 text-green-800" : "bg-gray-100 text-gray-700"}`}
                    >
                      {source.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-gray-600">{dateFormatter.format(new Date(source.created_at))}</td>
                  <td className="px-4 py-3 text-gray-600">{dateFormatter.format(new Date(source.updated_at))}</td>
                  <td className="px-4 py-3 space-x-2">
                    <button
                      onClick={() => onViewDetails?.(source.id)}
                      className="rounded-md bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700 hover:bg-blue-100"
                    >
                      مشاهده جزئیات
                    </button>
                    <button
                      onClick={() => openEdit(source)}
                      className="rounded-md border border-gray-200 px-3 py-1 text-xs font-medium text-gray-700 hover:bg-gray-100"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => toggleActive(source)}
                      className={`rounded-md px-3 py-1 text-xs font-medium disabled:cursor-not-allowed disabled:opacity-70 ${source.is_active ? "bg-amber-50 text-amber-700" : "bg-green-50 text-green-700"}`}
                      disabled={busySourceId !== null}
                    >
                      {busySourceId === source.id ? "Working…" : source.is_active ? "Disable" : "Enable"}
                    </button>
                    <button
                      onClick={() => handleReschedule(source)}
                      className="rounded-md bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 disabled:cursor-not-allowed disabled:opacity-70"
                      disabled={busySourceId !== null}
                    >
                      {busySourceId === source.id ? "Working…" : "Reschedule"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationControls
          currentPage={pageSafe}
          totalPages={totalPages}
          pageSize={pageSize}
          pageSizeOptions={pageSizeOptions}
          onPageChange={setPage}
          onPageSizeChange={setPageSize}
        />
      </div>

      {isModalOpen && (
        <div className="fixed inset-0 z-10 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-2xl rounded-lg bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-gray-900">{editing ? "Edit Source" : "Create Source"}</h3>
              <button onClick={closeModal} className="text-gray-500 hover:text-gray-700">
                ✕
              </button>
            </div>
            {editing && (
              <p className="mt-2 text-sm text-amber-700">
                Kind و Seed URL فقط هنگام ایجاد قابل تنظیم هستند.
              </p>
            )}
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <label className="text-sm">
                <span className="text-gray-700">Name</span>
                <input
                  className="mt-1 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={formState.name}
                  onChange={(e) => setFormState({ ...formState, name: e.target.value })}
                />
              </label>
              <label className="text-sm">
                <span className="text-gray-700">Kind</span>
                <select
                  className="mt-1 w-full rounded-md border-gray-300 bg-gray-50 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-70"
                  value={formState.kind}
                  onChange={(e) => setFormState({ ...formState, kind: e.target.value as SourceKind })}
                  disabled={editing !== null}
                >
                  <option value="WEBSITE">WEBSITE</option>
                  <option value="RSS">RSS</option>
                  <option value="API">API</option>
                </select>
              </label>
              <label className="text-sm md:col-span-2">
                <span className="text-gray-700">Seed URL</span>
                <input
                  className="mt-1 w-full rounded-md border-gray-300 bg-gray-50 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500 disabled:cursor-not-allowed disabled:opacity-70"
                  value={formState.seed_url}
                  onChange={(e) => setFormState({ ...formState, seed_url: e.target.value })}
                  disabled={editing !== null}
                  readOnly={editing !== null}
                />
              </label>
              <label className="text-sm">
                <span className="text-gray-700">Sitemap URL</span>
                <input
                  className="mt-1 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={formState.sitemap_url ?? ""}
                  onChange={(e) => setFormState({ ...formState, sitemap_url: e.target.value })}
                />
              </label>
              <label className="text-sm">
                <span className="text-gray-700">Language</span>
                <input
                  className="mt-1 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={formState.language ?? ""}
                  onChange={(e) => setFormState({ ...formState, language: e.target.value })}
                />
              </label>
              <label className="text-sm">
                <span className="text-gray-700">Category</span>
                <input
                  className="mt-1 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={formState.category ?? ""}
                  onChange={(e) => setFormState({ ...formState, category: e.target.value })}
                />
              </label>
              <label className="text-sm">
                <span className="text-gray-700">Priority</span>
                <input
                  type="number"
                  className="mt-1 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={formState.priority ?? 0}
                  onChange={(e) => setFormState({ ...formState, priority: Number(e.target.value) })}
                />
              </label>
              <label className="text-sm md:col-span-2">
                <span className="text-gray-700">Crawl Policy (JSON)</span>
                <textarea
                  className="mt-1 h-24 w-full rounded-md border-gray-300 px-3 py-2 text-sm shadow-sm focus:border-blue-500 focus:ring-blue-500"
                  value={policyText}
                  onChange={(e) => setPolicyText(e.target.value)}
                  placeholder={`{\n  "depth": 2\n}`}
                />
              </label>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button
                onClick={closeModal}
                className="rounded-md border border-gray-200 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
              >
                Cancel
              </button>
              <button
                onClick={handleSubmit}
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
              >
                {editing ? "Save changes" : "Create"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
