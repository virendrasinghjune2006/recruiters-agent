import type {
  Job,
  JobCreatePayload,
  JobCreateResponse,
  JobDeleteResponse,
  JobUpdatePayload,
} from "../../types/job";
import type { JobListResponse } from "../../types/pagination";
import type { AnalysisResetResponse, JobAnalysisStatus } from "../../types/analysis";
import { apiFetch, buildQuery } from "./http";

/**
 * `analysis_status` is case-SENSITIVE lowercase (contract §5) — this is
 * widened to string here so callers can construct raw queries, but every UI
 * value must come from ANALYSIS_STATUSES.
 */
export interface JobFilters {
  search?: string;
  source?: string;
  company?: string;
  location?: string;
  skill?: string;
  tag?: string;
  category?: string;
  employment_type?: string;
  work_mode?: string;
  seniority?: string;
  analysis_status?: string;
  is_applied?: boolean;
  is_walkin?: boolean;
  posted_after?: string;
  posted_before?: string;
  discovered_after?: string;
  discovered_before?: string;
  /** JD present (description length >= threshold). */
  has_jd?: boolean;
  /** Third status flag. */
  is_not_interested?: boolean;
  /** Who applied: "user" | "agent". */
  application_source?: string;
  /** "active" (default window) | "stale" (older) | "all". */
  activity?: string;
  active_job_days?: number;
  page?: number;
  page_size?: number;
}

export function listJobs(filters: JobFilters): Promise<JobListResponse> {
  return apiFetch<JobListResponse>(`/jobs${buildQuery({ ...filters })}`);
}

export function getJob(id: number): Promise<Job> {
  return apiFetch<Job>(`/jobs/${id}`);
}

export function createJob(payload: JobCreatePayload): Promise<JobCreateResponse> {
  return apiFetch<JobCreateResponse>("/jobs", { method: "POST", body: payload });
}

export function updateJob(id: number, updates: JobUpdatePayload): Promise<Job> {
  return apiFetch<Job>(`/jobs/${id}`, { method: "PATCH", body: updates });
}

/** Supports an admin "manual entry / merge" flow — hidden behind a menu. */
export function deleteJob(id: number): Promise<JobDeleteResponse> {
  return apiFetch<JobDeleteResponse>(`/jobs/${id}`, { method: "DELETE" });
}

export function markJobApplied(
  id: number,
  value: boolean,
  applicationSource?: "user" | "agent",
): Promise<Job> {
  const params = new URLSearchParams({ value: String(value) });
  if (applicationSource) params.set("application_source", applicationSource);
  return apiFetch<Job>(`/jobs/${id}/applied?${params.toString()}`, { method: "PATCH" });
}

export function markJobWalkin(id: number, value: boolean): Promise<Job> {
  return apiFetch<Job>(`/jobs/${id}/walkin?value=${value}`, { method: "PATCH" });
}

export function markJobNotInterested(id: number, value: boolean): Promise<Job> {
  return apiFetch<Job>(`/jobs/${id}/not-interested?value=${value}`, { method: "PATCH" });
}

/** Manual stale-job cleanup — POST /jobs/prune?days=N. */
export function pruneOldJobs(
  days: number,
  keepApplied = true,
): Promise<{ days: number; cutoff: string; deleted: number }> {
  const params = new URLSearchParams({
    days: String(days),
    keep_applied: String(keepApplied),
  });
  return apiFetch<{ days: number; cutoff: string; deleted: number }>(
    `/jobs/prune?${params.toString()}`,
    { method: "POST" },
  );
}

export function getJobAnalysis(id: number): Promise<JobAnalysisStatus> {
  return apiFetch<JobAnalysisStatus>(`/jobs/${id}/analysis`);
}

export function resetJobAnalysis(id: number): Promise<AnalysisResetResponse> {
  return apiFetch<AnalysisResetResponse>(`/jobs/${id}/analysis/reset`, { method: "POST" });
}
