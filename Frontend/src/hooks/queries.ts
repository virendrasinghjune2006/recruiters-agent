import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deleteJob,
  getJob,
  getJobAnalysis,
  listJobs,
  markJobApplied,
  markJobNotInterested,
  markJobWalkin,
  pruneOldJobs,
  resetJobAnalysis,
  type JobFilters,
} from "../lib/api/jobs";
import { getAnalysisStats, getJobStats } from "../lib/api/stats";
import {
  getAnalysisDashboard,
  getAnalysisLogs,
  getAnalysisRun,
  listAnalysisRuns,
  startAnalysisRun,
  type DateFilter,
} from "../lib/api/analysis";
import type { LogFilters } from "../types/analysis";
import {
  getWorkerRun,
  listWorkerRuns,
  startWorkerScrape,
} from "../lib/api/worker";
import { getMcpServers } from "../lib/api/mcp";
import {
  createInvite,
  createMcpToken,
  deleteInvite,
  listInvites,
  listMcpTokens,
  listPreferences,
  revokeMcpToken,
  updatePreferences,
  type InviteInput,
  type McpTokenInput,
  type PreferencesInput,
} from "../lib/api/auth";
import {
  connectDrive,
  deleteResume,
  disconnectDrive,
  exchangeDriveToken,
  getDriveStatus,
  listResumes,
  syncResumes,
  updateResume,
  uploadResumeFile,
  type ResumeUpdate,
} from "../lib/api/resumes";
import { POLL_INTERVAL_MS } from "../config/api";

/**
 * Central query hooks (§16/§19). Components → these hooks → api functions →
 * http client. Polling ~30s for operational data; brief pages stay rarer
 * since data is awaited per navigation anyway.
 */

export const queryKeys = {
  jobStats: ["jobs", "stats"] as const,
  analysisStats: ["jobs", "analysis", "stats"] as const,
  jobs: (filters: JobFilters) => ["jobs", "list", filters] as const,
  job: (id: number) => ["jobs", "detail", id] as const,
  jobAnalysis: (id: number) => ["jobs", "analysis", id] as const,
  workerRuns: ["worker", "runs"] as const,
  workerRun: (id: number) => ["worker", "run", id] as const,
  mcpServers: ["mcp", "servers"] as const,
  mcpTokens: ["mcp", "tokens"] as const,
  invites: ["auth", "invites"] as const,
  analysisDashboard: ["analysis", "dashboard"] as const,
  analysisRuns: ["analysis", "runs"] as const,
  analysisRun: (id: number) => ["analysis", "runs", id] as const,
  analysisLogs: (filters: LogFilters) => ["analysis", "logs", filters] as const,
};

export function useJobStats(poll = true) {
  return useQuery({
    queryKey: queryKeys.jobStats,
    queryFn: getJobStats,
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

export function useAnalysisStats(poll = true) {
  return useQuery({
    queryKey: queryKeys.analysisStats,
    queryFn: getAnalysisStats,
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

export function useJobs(filters: JobFilters, poll = false) {
  return useQuery({
    queryKey: queryKeys.jobs(filters),
    queryFn: () => listJobs(filters),
    placeholderData: (prev) => prev,
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

export function useJob(id: number, pollAnalysisSeparately = false) {
  return useQuery({
    queryKey: queryKeys.job(id),
    queryFn: () => getJob(id),
    enabled: Number.isFinite(id) && id > 0,
    refetchInterval: pollAnalysisSeparately ? POLL_INTERVAL_MS : false,
  });
}

export function useJobAnalysis(id: number, poll = true) {
  return useQuery({
    queryKey: queryKeys.jobAnalysis(id),
    queryFn: () => getJobAnalysis(id),
    enabled: Number.isFinite(id) && id > 0,
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

export function useWorkerRuns(poll = true) {
  return useQuery({
    queryKey: queryKeys.workerRuns,
    queryFn: () => listWorkerRuns(20),
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

export function useWorkerRun(id: number, poll = false) {
  return useQuery({
    queryKey: queryKeys.workerRun(id),
    queryFn: () => getWorkerRun(id),
    enabled: Number.isFinite(id),
    refetchInterval: poll ? POLL_INTERVAL_MS : false,
  });
}

/**
 * MCP server metadata (§11b) is static while the backend process runs —
 * no polling (avoids pointless traffic). "Try again" / command-palette
 * refresh still force a refetch on demand; network failures surface via
 * the global backend-down banner as on every other page.
 */
export function useMcpServers() {
  return useQuery({
    queryKey: queryKeys.mcpServers,
    queryFn: getMcpServers,
    staleTime: Infinity,
  });
}

/* ------------------- Auth management (contract §12) -------------------- */

/** MCP personal access tokens for the signed-in user. */
export function useMcpTokens() {
  return useQuery({
    queryKey: queryKeys.mcpTokens,
    queryFn: listMcpTokens,
  });
}

/** Admin only: issued invitations. 403 for regular members. */
export function useInvites(enabled = true) {
  return useQuery({
    queryKey: queryKeys.invites,
    queryFn: listInvites,
    enabled,
  });
}

export function useCreateMcpTokenMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: McpTokenInput) => createMcpToken(input),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.mcpTokens });
    },
  });
}

export function useRevokeMcpTokenMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => revokeMcpToken(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.mcpTokens });
    },
  });
}

export function useCreateInviteMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: InviteInput) => createInvite(input),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.invites });
    },
  });
}

export function useDeleteInviteMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => deleteInvite(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.invites });
    },
  });
}

/* --------------------- Runtime user preferences ---------------------- */

export function usePreferences() {
  return useQuery({
    queryKey: ["auth", "preferences"] as const,
    queryFn: listPreferences,
  });
}

export function useUpdatePreferencesMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: PreferencesInput) => updatePreferences(input),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["auth", "preferences"] });
    },
  });
}

/* ------------------------- Resumes ----------------------------------- */

export function useResumes() {
  return useQuery({
    queryKey: ["resumes"] as const,
    queryFn: listResumes,
  });
}

export function useCreateResumeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { file: File; name?: string; description?: string }) =>
      uploadResumeFile(input.file, input.name, input.description),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes"] as const });
    },
  });
}

export function useUpdateResumeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, updates }: { id: number; updates: ResumeUpdate }) =>
      updateResume(id, updates),
    onSuccess: (_data, _vars) => {
      void qc.invalidateQueries({ queryKey: ["resumes"] as const });
    },
  });
}

export function useDeleteResumeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => deleteResume(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes"] as const });
    },
  });
}

export function useSyncResumeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => syncResumes(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes"] as const });
    },
  });
}

export function useDriveStatus() {
  return useQuery({
    queryKey: ["resumes", "drive", "status"] as const,
    queryFn: getDriveStatus,
  });
}

export function useConnectDriveMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => connectDrive(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes", "drive", "status"] as const });
    },
  });
}

export function useExchangeDriveTokenMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (code: string) => exchangeDriveToken(code),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes", "drive", "status"] as const });
    },
  });
}

export function useDisconnectDriveMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => disconnectDrive(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["resumes", "drive", "status"] as const });
    },
  });
}

/* ------------------- JD Analyzer agent (§10b) -------------------------- */

/** pollMs: interval in ms, or false to disable polling. */
export function useAnalysisDashboard(pollMs: number | false = POLL_INTERVAL_MS) {
  return useQuery({
    queryKey: queryKeys.analysisDashboard,
    queryFn: getAnalysisDashboard,
    refetchInterval: pollMs,
  });
}

export function useAnalysisRuns(
  limit = 20,
  pollMs: number | false = POLL_INTERVAL_MS,
) {
  return useQuery({
    queryKey: queryKeys.analysisRuns,
    queryFn: () => listAnalysisRuns(limit),
    refetchInterval: pollMs,
  });
}

export function useAnalysisRun(id: number, pollMs: number | false = false) {
  return useQuery({
    queryKey: queryKeys.analysisRun(id),
    queryFn: () => getAnalysisRun(id),
    enabled: Number.isFinite(id),
    refetchInterval: pollMs,
  });
}

export function useAnalysisLogs(
  filters: LogFilters,
  pollMs: number | false = POLL_INTERVAL_MS,
) {
  return useQuery({
    queryKey: queryKeys.analysisLogs(filters),
    queryFn: () => getAnalysisLogs(filters),
    placeholderData: (prev) => prev,
    refetchInterval: pollMs,
  });
}

/* ----------------------------- Mutations ------------------------------ */

export function useMarkAppliedMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: { value: boolean; applicationSource?: "user" | "agent" }) =>
      markJobApplied(id, vars.value, vars.applicationSource),
    onSuccess: (job) => {
      qc.setQueryData(queryKeys.job(id), job);
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
    },
  });
}

export function useMarkWalkinMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (value: boolean) => markJobWalkin(id, value),
    onSuccess: (job) => {
      qc.setQueryData(queryKeys.job(id), job);
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
    },
  });
}

export function useMarkNotInterestedMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (value: boolean) => markJobNotInterested(id, value),
    onSuccess: (job) => {
      qc.setQueryData(queryKeys.job(id), job);
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
    },
  });
}

/** Manual stale-job cleanup (Settings → "Delete jobs older than N days"). */
export function usePruneOldJobsMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (vars: { days: number; keepApplied?: boolean }) =>
      pruneOldJobs(vars.days, vars.keepApplied ?? true),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
    },
  });
}

export function useDeleteJobMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => deleteJob(id),
    onSuccess: (_data, id) => {
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
      void qc.invalidateQueries({ queryKey: queryKeys.job(id) });
    },
  });
}

export function useResetAnalysisMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => resetJobAnalysis(id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.job(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.jobAnalysis(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.analysisStats });
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
    },
  });
}

export function useStartAnalysisMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (dateFilter?: DateFilter) => startAnalysisRun(dateFilter),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.analysisRuns });
      void qc.invalidateQueries({ queryKey: queryKeys.analysisDashboard });
      void qc.invalidateQueries({ queryKey: queryKeys.analysisStats });
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: ["analysis", "logs"] });
    },
  });
}

export function useRunScrapeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => startWorkerScrape(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.workerRuns });
      void qc.invalidateQueries({ queryKey: ["jobs", "list"] });
      void qc.invalidateQueries({ queryKey: queryKeys.jobStats });
      void qc.invalidateQueries({ queryKey: queryKeys.analysisStats });
    },
  });
}
