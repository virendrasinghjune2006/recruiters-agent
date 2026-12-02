import type { WorkerRun, WorkerRunListResponse, WorkerRunSummary } from "../../types/worker";
import { apiFetch, buildQuery } from "./http";

export function listWorkerRuns(limit = 20): Promise<WorkerRunListResponse> {
  return apiFetch<WorkerRunListResponse>(`/worker/runs${buildQuery({ limit })}`);
}

export function getWorkerRun(id: number): Promise<WorkerRun> {
  return apiFetch<WorkerRun>(`/worker/runs/${id}`);
}

/**
 * Synchronous and can take MINUTES — callers must render clear progress
 * communication, never block the whole UI. Failure may surface as HTTP 500
 * (contract §11).
 */
export function startWorkerScrape(): Promise<WorkerRunSummary> {
  return apiFetch<WorkerRunSummary>("/worker/scrape", { method: "POST" });
}
