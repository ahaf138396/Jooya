export type { components, operations, paths } from "./radar";

import type { components } from "./radar";

export type AnalysisRunRead = components["schemas"]["AnalysisRunRead"];
export type AnalysisRunList = components["schemas"]["AnalysisRunList"];
export type SourceKind = components["schemas"]["SourceKind"];
export type SourceCreate = components["schemas"]["SourceCreate"];
export type SourceUpdate = components["schemas"]["SourceUpdate"];
export type SourceRead = components["schemas"]["SourceRead"];
export type SourceListResponse = components["schemas"]["SourceListResponse"];
export type PaginationMeta = components["schemas"]["PaginationMeta"];
export type FrontierStatus = components["schemas"]["FrontierStatus"];
export type FrontierEntry = components["schemas"]["FrontierEntry"];
export type StatsRead = components["schemas"]["StatsRead"];
export type SchedulerRunResponse = components["schemas"]["SchedulerRunResponse"];
export type OperationResponse = components["schemas"]["OperationResponse"];
export type HealthResponse = components["schemas"]["HealthResponse"];
export type ReadyResponse = components["schemas"]["ReadyResponse"];
export type ValidationRequest = components["schemas"]["ValidationRequest"];
export type ValidationResponse = components["schemas"]["ValidationResponse"];
