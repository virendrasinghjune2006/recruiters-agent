/** GET /jobs/stats — overall counters (§9). */
export interface JobStats {
  total: number;
  applied: number;
  unapplied: number;
  walkins: number;
  /** Applications submitted by the agent (applied_by=agent). */
  applied_by_user: number;
  /** Applications submitted by the user (applied_by=user). */
  applied_by_agent: number;
  /** Jobs flagged not-interested. */
  not_interested: number;
}

/** Worker run (§11): status is running | completed | failed. */
export type WorkerRunStatus = "running" | "completed" | "failed";

export interface WorkerRun {
  id: number;
  started_at: string | null;
  finished_at: string | null;
  status: WorkerRunStatus;
  emails_found: number;
  emails_processed: number;
  emails_skipped: number;
  emails_failed: number;
  jobs_found: number;
  jobs_created: number;
  jobs_existing: number;
  error_message: string | null;
}

export interface WorkerRunListResponse {
  items: WorkerRun[];
}

export interface WorkerRunSummary {
  worker_run_id: number;
  emails_found: number;
  emails_processed: number;
  emails_skipped: number;
  emails_failed: number;
  jobs_found: number;
  jobs_created: number;
  jobs_existing: number;
  status: WorkerRunStatus;
}
