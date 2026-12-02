/**
 * Job Intelligence APIs (Docs/api/api-contract §10b) + dashboard/logs (§10b
 * extensions). Hand-typed like the rest of lib/api.
 */
import type {
  AnalysisDashboard,
  AnalysisRun,
  AnalysisRunListResponse,
  AnalysisRunStarted,
  DateFilter,
  LogEntryListResponse,
  LogFilters,
} from "../../types/analysis";
import { apiFetch, buildQuery } from "./http";

export type { DateFilter };

/** date_filter omitted for the default (all pending) behavior. */
export function startAnalysisRun(
  dateFilter?: DateFilter,
): Promise<AnalysisRunStarted> {
  return apiFetch<AnalysisRunStarted>("/analysis/run", {
    method: "POST",
    body: dateFilter ? { date_filter: dateFilter } : undefined,
  });
}

export function listAnalysisRuns(limit = 20): Promise<AnalysisRunListResponse> {
  return apiFetch<AnalysisRunListResponse>(
    `/analysis/runs${buildQuery({ limit })}`,
  );
}

export function getAnalysisRun(id: number): Promise<AnalysisRun> {
  return apiFetch<AnalysisRun>(`/analysis/runs/${id}`);
}

/** One aggregate payload powering the analyzer dashboard. */
export function getAnalysisDashboard(): Promise<AnalysisDashboard> {
  return apiFetch<AnalysisDashboard>("/analysis/dashboard");
}

/**
 * Log filters map 1:1 to query params; undefined values are dropped by
 * buildQuery, so only defined filters reach the URL.
 */
export function getAnalysisLogs(
  filters: LogFilters = {},
): Promise<LogEntryListResponse> {
  return apiFetch<LogEntryListResponse>(
    `/analysis/logs${buildQuery({ ...filters })}`,
  );
}
