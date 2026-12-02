import { apiFetch } from "./http";

/**
 * Typed access for the auth-management surface: admin invites and
 * per-user MCP personal access tokens.
 *
 * Contract source of truth: Docs/api/api-contract.md §12 (auth). Session
 * lifecycle endpoints (login/refresh/logout/register) live in
 * lib/auth/authClient.ts — they must run BEFORE any query hook exists.
 */

export interface AuthTokenInfo {
  id: number;
  name: string | null;
  scopes: string[];
  invite_email: string | null;
  created_at: string | null;
  last_used_at: string | null;
  expires_at: string | null;
  revoked: boolean;
}

export interface InvitesResponse {
  items: AuthTokenInfo[];
}

export interface McpTokensResponse {
  items: AuthTokenInfo[];
}

export interface CreatedInvite {
  /** Shown ONCE — the raw token never leaves this response object. */
  invite_token: string;
  expires_in_hours: number;
}

export interface CreatedMcpToken {
  /** Shown ONCE — the raw token never leaves this response object. */
  mcp_token: string;
  name: string;
}

export interface InviteInput {
  email?: string;
  name?: string;
  expires_in_hours?: number;
}

export interface McpTokenInput {
  name: string;
  expires_in_days?: number;
}

/* --------------------------- Preferences ------------------------------ */

/**
 * Runtime settings the user edits in Settings (plan v2). Values the
 * backend knows nothing about are impossible by contract (the PUT model
 * rejects unknown keys); defaults come from the backend env fallbacks.
 */
export interface Preferences {
  mail_delete_after_extract: boolean;
  jd_analysis_retries: number;
  jd_analysis_batch_size: number;
  active_job_days: number;
  jobs_auto_delete_enabled: boolean;
  jobs_auto_delete_days: number;
  resumes_sync_mode: "auto" | "manual";
  resumes_sync_interval_minutes: number;
  gmail_email: string | null;
  gmail_password: string | null;
  gmail_password_set: boolean;
  drive_client_id: string | null;
  drive_client_secret: string | null;
  drive_folder_id: string | null;
  drive_refresh_token: string | null;
}

export interface PreferencesResponse {
  preferences: Preferences;
  field_descriptions: Record<string, unknown>;
}

export interface PreferencesInput {
  mail_delete_after_extract?: boolean;
  jd_analysis_retries?: number;
  jd_analysis_batch_size?: number;
  active_job_days?: number;
  jobs_auto_delete_enabled?: boolean;
  jobs_auto_delete_days?: number;
  resumes_sync_mode?: "auto" | "manual";
  resumes_sync_interval_minutes?: number;
  gmail_email?: string | null;
  gmail_password?: string | null;
  drive_client_id?: string | null;
  drive_client_secret?: string | null;
  drive_folder_id?: string | null;
}

export function getPreferences(): Promise<PreferencesResponse> {
  return apiFetch<PreferencesResponse>("/api/auth/preferences");
}

export function listPreferences(): Promise<PreferencesResponse> {
  return apiFetch<PreferencesResponse>("/api/auth/preferences");
}

export function updatePreferences(
  input: PreferencesInput,
): Promise<PreferencesResponse> {
  return apiFetch<PreferencesResponse>("/api/auth/preferences", {
    method: "PUT",
    body: input,
  });
}

/* ------------------------------- invites ------------------------------ */

export function listInvites(): Promise<InvitesResponse> {
  return apiFetch<InvitesResponse>("/api/auth/invites");
}

export function createInvite(
  input: InviteInput,
): Promise<CreatedInvite> {
  return apiFetch<CreatedInvite>("/api/auth/invites", { method: "POST", body: input });
}

export function deleteInvite(id: number): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>(`/api/auth/invites/${id}`, { method: "DELETE" });
}

/* ------------------------------ MCP tokens ---------------------------- */

export function listMcpTokens(): Promise<McpTokensResponse> {
  return apiFetch<McpTokensResponse>("/api/mcp-tokens");
}

export function createMcpToken(
  input: McpTokenInput,
): Promise<CreatedMcpToken> {
  return apiFetch<CreatedMcpToken>("/api/mcp-tokens", { method: "POST", body: input });
}

export function revokeMcpToken(id: number): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>(`/api/mcp-tokens/${id}`, { method: "DELETE" });
}
