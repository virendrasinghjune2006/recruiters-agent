/** Types mirroring the Job Intelligence + JD Analyzer contract sections. */

/** Case-sensitive lowercase analysis_status enum (contract §5, A5). */
export type JobAnalysisStatusValue =
  | "pending"
  | "processing"
  | "completed"
  | "failed"
  | "no_jd";

/** GET /jobs/analysis/stats (contract §9) — calling it never mutates state. */
export interface AnalysisStats {
  pending: number;
  processing: number;
  completed: number;
  failed: number;
  no_jd: number;
  analysis_retries_configured: number;
  analysis_version: number;
}

/** GET /jobs/{job_id}/analysis (contract §10) — statuses, not full fields. */
export interface JobAnalysisStatus {
  found: boolean;
  job_id: number;
  analysis_status: JobAnalysisStatusValue;
  analysis_version: number | null;
  analysis_attempts: number;
  analysis_error: string | null;
  analyzed_at: string | null;
  has_description: boolean;
  jd_fetch_status: string | null;
}

/** POST /jobs/{job_id}/analysis/reset (contract §10). */
export interface AnalysisResetResponse {
  reset: boolean;
  job_id: number;
  analysis_status: JobAnalysisStatusValue;
}

/** Types mirroring Docs/api/api-contract §10b (Job Intelligence APIs). */

export type AnalysisRunStatus = "running" | "completed" | "failed";

export type DateFilterType =
  | "today"
  | "tomorrow"
  | "last_7_days"
  | "custom"
  | "all_pending";

export interface DateFilter {
  type: DateFilterType;
  start_date?: string;
  end_date?: string;
}

/** GET /analysis/runs item shape (and GET /analysis/runs/{run_id}). */
export interface AnalysisRun {
  run_id: number;
  status: AnalysisRunStatus;
  started_at: string | null;
  finished_at: string | null;
  jobs_selected: number;
  jobs_no_jd: number;
  jobs_analyzed: number;
  jobs_failed: number;
  batch_size: number;
  batches_processed: number;
  date_filter: string | null;
  error_message: string | null;
}

export interface AnalysisRunListResponse {
  items: AnalysisRun[];
}

/** POST /analysis/run response. */
export interface AnalysisRunStarted {
  run_id: number;
  status: "started";
}

export interface CategoryCount {
  category: string;
  count: number;
}

export interface PlatformCount {
  source: string;
  count: number;
}

export interface JdAvailabilityRow {
  source: string;
  total: number;
  with_jd: number;
  partial_jd: number;
  without_jd: number;
}

export interface TimelinePoint {
  date: string;
  discovered: number;
  analyzed: number;
  errors: number;
}

export interface AnalysisDashboard {
  generated_at: string;
  jobs: {
    total: number;
    pending: number;
    processing: number;
    completed: number;
    failed: number;
    no_jd: number;
    analyzed_today: number;
    analyzed_last_7_days: number;
  };
  jd_availability: {
    with_jd: number;
    partial_jd: number;
    without_jd: number;
    full_min_chars: number;
    by_platform: JdAvailabilityRow[];
  };
  categories: CategoryCount[];
  platforms: PlatformCount[];
  timeline: TimelinePoint[];
  runs: {
    latest: AnalysisRun | null;
    total_runs: number;
    jobs_selected_total: number;
    jobs_analyzed_total: number;
    jobs_failed_total: number;
    jobs_no_jd_total: number;
    batches_processed_total: number;
    avg_jobs_per_run: number | null;
    avg_batch_size: number | null;
    avg_duration_seconds: number | null;
    success_rate: number | null;
    failure_rate: number | null;
  };
}

/** GET /analysis/logs item (log_entries). */
export type LogLevel = "INFO" | "WARNING" | "ERROR" | "CRITICAL";
export type LogKind = "app" | "error";

export interface LogEntry {
  id: number;
  created_at: string;
  level: LogLevel;
  kind: LogKind;
  component: string;
  run_id: number | null;
  message: string;
  detail: string | null;
}

export interface LogEntryListResponse {
  items: LogEntry[];
  total: number;
}

export interface LogFilters {
  kind?: LogKind;
  level?: string;
  component?: string;
  run_id?: number;
  q?: string;
  /** ISO date YYYY-MM-DD — inclusive local-day start (backend resolves). */
  since?: string;
  limit?: number;
  offset?: number;
}
