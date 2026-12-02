import { apiFetch } from "./http";

/**
 * Resume surface (plan v2 — resumes module, Backend/resumes).
 *
 * GET/POST/PATCH/DELETE /resumes; Drive endpoints under
 * /resumes/drive/{status,connect,token,disconnect}; sync via
 * POST /resumes/sync. Contract source of truth:
 * Backend/resumes/routes.py + Backend/resumes/drive_sync.py.
 */

export interface Resume {
  id: number;
  name: string;
  source: "local" | "drive";
  drive_file_id: string | null;
  filename: string | null;
  mime_type: string | null;
  size: number | null;
  content: string | null;
  description: string | null;
  is_default: boolean;
  created_at: string | null;
}

export interface ResumeListResponse {
  items: Resume[];
}

export interface ResumeUpdate {
  name?: string;
  description?: string;
  is_default?: boolean;
}

export interface ResumeCreateInput {
  name?: string;
  source?: "local" | "drive";
  drive_file_id?: string | null;
  filename?: string | null;
  mime_type?: string | null;
  size?: number | null;
  content?: string | null;
  description?: string | null;
}

export interface DriveStatus {
  configured: boolean;
  connected: boolean;
  folder_id: string | null;
  sync_mode: "auto" | "manual";
  interval_minutes: number;
}

export interface DriveConnectResponse {
  authorization_url: string;
}

export interface DriveTokenResponse {
  ok: boolean;
  connected: boolean;
}

export interface ResumeSyncReport {
  ok: boolean;
  added: number;
  updated: number;
  removed: number;
  text_extraction_failed: number;
  total: number;
}

export function listResumes(): Promise<ResumeListResponse> {
  return apiFetch<ResumeListResponse>("/resumes");
}

export function createResume(
  input: ResumeCreateInput,
): Promise<Resume> {
  return apiFetch<Resume>("/resumes", {
    method: "POST",
    body: input,
  });
}

export function updateResume(
  id: number,
  updates: ResumeUpdate,
): Promise<Resume> {
  return apiFetch<Resume>(`/resumes/${id}`, {
    method: "PATCH",
    body: updates,
  });
}

export function deleteResume(id: number): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>(`/resumes/${id}`, { method: "DELETE" });
}

export async function uploadResumeFile(
  file: File,
  name?: string,
  description?: string,
): Promise<Resume> {
  const form = new FormData();
  form.append("file", file);
  if (name) form.append("name", name);
  if (description) form.append("description", description);
  return apiFetch<Resume>("/resumes", { method: "POST", body: form });
}

export function syncResumes(): Promise<ResumeSyncReport> {
  return apiFetch<ResumeSyncReport>("/resumes/sync", { method: "POST" });
}

export function getDriveStatus(): Promise<DriveStatus> {
  return apiFetch<DriveStatus>("/resumes/drive/status");
}

export function connectDrive(): Promise<DriveConnectResponse> {
  return apiFetch<DriveConnectResponse>("/resumes/drive/connect", {
    method: "POST",
  });
}

export function exchangeDriveToken(code: string): Promise<DriveTokenResponse> {
  return apiFetch<DriveTokenResponse>("/resumes/drive/token", {
    method: "POST",
    body: { code },
  });
}

export function disconnectDrive(): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>("/resumes/drive/disconnect", {
    method: "POST",
  });
}
