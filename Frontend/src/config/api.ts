/**
 * API configuration — the base URL for the Job Scraper FastAPI backend.
 *
 * Source of truth: Docs/api/api-contract.md §2 (default http://localhost:8000).
 * Override per environment with VITE_API_BASE_URL.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
  (import.meta.env.DEV ? "" : "http://localhost:8000");

const VITE_MCP_URL = import.meta.env.VITE_MCP_URL as string | undefined;

/**
 * MCP endpoint (Docs/api/api-contract.md §11b — MCP over Streamable HTTP). It is
 * served by the same backend process at `/mcp`, so it derives from
 * API_BASE_URL and production only changes one setting. VITE_MCP_URL
 * exists for split deployments where MCP runs on a separate origin.
 */
export const MCP_URL: string = VITE_MCP_URL ?? `${API_BASE_URL}/mcp`;

/** Whether MCP_URL came from an explicit env override (split deployment). */
export const MCP_URL_IS_OVERRIDE = VITE_MCP_URL !== undefined;

/** Default polling cadence for operational data (task §47). */
export const POLL_INTERVAL_MS = 30_000;
