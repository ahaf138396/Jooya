// Generated from the Jooya Radar OpenAPI specification
export type SourceKind = "WEBSITE" | "RSS" | "API";

export interface SourceCreate {
  name: string;
  kind: SourceKind;
  seed_url: string;
  sitemap_url?: string | null;
  language?: string | null;
  category?: string | null;
  priority?: number;
  crawl_policy?: Record<string, unknown> | null;
}

export interface SourceUpdate {
  name?: string | null;
  sitemap_url?: string | null;
  language?: string | null;
  category?: string | null;
  priority?: number | null;
  is_active?: boolean | null;
  crawl_policy?: Record<string, unknown> | null;
}

export interface SourceListResponse {
  items: SourceRead[];
  meta: PaginationMeta;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
}

export interface SourceRead {
  id: number;
  name: string;
  kind: SourceKind;
  seed_url: string;
  sitemap_url?: string | null;
  language?: string | null;
  category?: string | null;
  priority: number;
  crawl_policy?: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type FrontierStatus =
  | "PENDING"
  | "SCHEDULED"
  | "IN_PROGRESS"
  | "DONE"
  | "FAILED"
  | "SKIPPED_ROBOTS";

export type ErrorCategory =
  | "NETWORK"
  | "ROBOTS"
  | "TIMEOUT"
  | "HTTP_ERROR"
  | "DNS"
  | "INVALID_MIME"
  | "UNEXPECTED";

export interface FrontierEntry {
  id: number;
  url: string;
  source_id: number;
  depth: number;
  priority: number;
  status: FrontierStatus;
  error_category?: ErrorCategory | null;
}

export interface StatsRead {
  source_id: number;
  total_discovered_urls: number;
  total_scheduled_urls: number;
  total_failed_urls: number;
  success_rate?: number | null;
  last_success_at?: string | null;
  last_failure_at?: string | null;
  updated_at: string;
}

export interface SchedulerRunResponse {
  sources: number;
  scheduled: number;
}

export interface ValidationRequest {
  url: string;
}

export interface ValidationResponse {
  host: string;
  source_id: number | null;
  robots_allowed: boolean;
  normalized_url: string;
}

export interface ValidationError {
  loc: Array<string | number>;
  msg: string;
  type: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}
