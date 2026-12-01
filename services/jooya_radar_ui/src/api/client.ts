//src/api/client.ts
import type {
  FrontierEntry,
  FrontierStatus,
  HealthResponse,
  OperationResponse,
  ReadyResponse,
  SchedulerRunResponse,
  SourceCreate,
  SourceKind,
  SourceListResponse,
  SourceRead,
  SourceUpdate,
  StatsRead,
  ValidationRequest,
  ValidationResponse,
} from "../types/generated";
import type { AnalysisRunRead, AnalysisRunList } from "../types";
import { getAccessToken, refreshAccessToken } from "./auth";
import { buildUrl } from "./config";
import { readApiErrorMessage } from "./errors";

const jsonHeaders = { "Content-Type": "application/json" };

type ApiVisibility = "public" | "private";

function withAuthHeaders(init?: RequestInit): RequestInit {
  const headers = new Headers(init?.headers);
  const token = getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return { ...init, headers };
}

async function request<T>(path: string, init?: RequestInit, visibility: ApiVisibility = "private"): Promise<T> {
  const url = buildUrl(path);
  const firstInit = visibility === "private" ? withAuthHeaders(init) : init;

  let response: Response;
  try {
    response = await fetch(url, firstInit);
  } catch (error) {
    throw new Error(`Failed to fetch ${url}: ${(error as Error).message}`);
  }

  if (visibility === "private" && response.status === 401) {
    const nextAccessToken = await refreshAccessToken();
    if (nextAccessToken) {
      response = await fetch(url, withAuthHeaders(init));
    }
  }

  return handleResponse<T>(response);
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    throw new Error(await readApiErrorMessage(response, `Request failed with status ${response.status}`));
  }

  const text = await response.text();

  if (!text || response.status === 204) {
    return undefined as T;
  }

  try {
    return JSON.parse(text) as T;
  } catch (error) {
    throw new Error(`Failed to parse response JSON: ${(error as Error).message}`);
  }
}

export async function fetchSources(params?: {
  is_active?: boolean | null;
  kind?: SourceKind | null;
  page?: number;
  page_size?: number;
}): Promise<SourceListResponse> {
  const query = new URLSearchParams();
  if (params?.is_active !== undefined) query.set("is_active", String(params.is_active));
  if (params?.kind) query.set("kind", params.kind);
  if (params?.page) query.set("page", String(params.page));
  if (params?.page_size) query.set("page_size", String(params.page_size));
  return request<SourceListResponse>(`/api/radar/v1/sources${query.toString() ? `?${query}` : ""}`);
}

export async function createSource(payload: SourceCreate): Promise<SourceRead> {
  return request<SourceRead>(`/api/radar/v1/sources`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(payload),
  });
}

export async function updateSource(sourceId: number, payload: SourceUpdate): Promise<SourceRead> {
  return request<SourceRead>(`/api/radar/v1/sources/${sourceId}`, {
    method: "PATCH",
    headers: jsonHeaders,
    body: JSON.stringify(payload),
  });
}

export async function enableSource(sourceId: number): Promise<SourceRead> {
  return request<SourceRead>(`/api/radar/v1/sources/${sourceId}/enable`, { method: "POST" });
}

export async function disableSource(sourceId: number): Promise<SourceRead> {
  return request<SourceRead>(`/api/radar/v1/sources/${sourceId}/disable`, { method: "POST" });
}

export async function rescheduleSeeds(sourceId: number): Promise<OperationResponse> {
  return request<OperationResponse>(`/api/radar/v1/sources/${sourceId}/reschedule-seeds`, { method: "POST" });
}

export async function fetchSourceDetail(sourceId: number): Promise<SourceRead> {
  return request<SourceRead>(`/api/radar/v1/sources/${sourceId}`);
}

export async function fetchSourceStats(sourceId: number): Promise<StatsRead> {
  return request<StatsRead>(`/api/radar/v1/sources/${sourceId}/stats`);
}

export async function fetchSourceStatsList(): Promise<StatsRead[]> {
  return request<StatsRead[]>(`/api/radar/v1/stats/sources`);
}

export async function createAnalysisRun(url: string): Promise<AnalysisRunRead> {
  return request<AnalysisRunRead>("/api/radar/v1/analysis-runs", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ url }),
  });
}

export async function fetchAnalysisRun(runId: string): Promise<AnalysisRunRead> {
  return request<AnalysisRunRead>(`/api/radar/v1/analysis-runs/${encodeURIComponent(runId)}`);
}

export async function fetchDemoAnalysisRun(): Promise<AnalysisRunRead> {
  return request<AnalysisRunRead>("/api/radar/v1/analysis-runs/demo");
}

export async function fetchAnalysisRuns(limit = 20): Promise<AnalysisRunList> {
  return request<AnalysisRunList>(`/api/radar/v1/analysis-runs?limit=${limit}`);
}

export async function fetchFrontierSample(params: {
  source_id?: number | null;
  status?: FrontierStatus | null;
  limit?: number;
}): Promise<FrontierEntry[]> {
  const query = new URLSearchParams();
  if (params.source_id !== undefined && params.source_id !== null) query.set("source_id", String(params.source_id));
  if (params.status) query.set("status", params.status);
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  return request<FrontierEntry[]>(`/api/radar/v1/debug/frontier/sample${query.toString() ? `?${query}` : ""}`);
}

export async function runSchedulerOnce(): Promise<SchedulerRunResponse> {
  return request<SchedulerRunResponse>(`/api/radar/v1/scheduler/run-once`, { method: "POST" });
}

export async function forceRecrawl(sourceId: number): Promise<OperationResponse> {
  return request<OperationResponse>(`/api/radar/v1/scheduler/source/${sourceId}/force-recrawl`, {
    method: "POST",
  });
}

export async function refreshSitemap(sourceId: number): Promise<OperationResponse> {
  return request<OperationResponse>(`/api/radar/v1/discovery/${sourceId}/sitemap/refresh`, { method: "POST" });
}

export async function refreshSeeds(sourceId: number): Promise<OperationResponse> {
  return request<OperationResponse>(`/api/radar/v1/discovery/${sourceId}/seed/refresh`, { method: "POST" });
}

export async function validateUrl(body: ValidationRequest): Promise<ValidationResponse> {
  return request<ValidationResponse>(`/api/radar/v1/discovery/validate-url`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify(body),
  });
}

export async function healthz(): Promise<HealthResponse> {
  return request<HealthResponse>(`/api/radar/v1/healthz`, undefined, "public");
}

export async function readyz(): Promise<ReadyResponse> {
  return request<ReadyResponse>(`/api/radar/v1/readyz`);
}
