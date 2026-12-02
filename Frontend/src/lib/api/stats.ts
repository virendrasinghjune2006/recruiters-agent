import type { JobStats } from "../../types/worker";
import type { AnalysisStats } from "../../types/analysis";
import { apiFetch } from "./http";

/** Calling analysis stats does NOT mutate analysis states (contract §9). */
export function getJobStats(): Promise<JobStats> {
  return apiFetch<JobStats>("/jobs/stats");
}

export function getAnalysisStats(): Promise<AnalysisStats> {
  return apiFetch<AnalysisStats>("/jobs/analysis/stats");
}
