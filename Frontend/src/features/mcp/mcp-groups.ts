import type { McpServerInfo, McpToolInfo } from "../../types/mcp";
import { API_BASE_URL, MCP_URL, MCP_URL_IS_OVERRIDE } from "../../config/api";

/**
 * Client-facing URL for a server endpoint (§5/§9 — no hard-coded
 * localhost). Today there is one server whose `endpoint_path` is joined
 * onto the configured API base; an explicit VITE_MCP_URL (split
 * deployment) wins when set. If a future backend exposes multiple servers
 * it should return absolute URLs, at which point the derivation below
 * collapses to a display of that value.
 */
export function mcpEndpointUrl(server: McpServerInfo): string {
  if (MCP_URL_IS_OVERRIDE) return MCP_URL;
  return `${API_BASE_URL}${server.endpoint_path}`;
}

/**
 * Presentational grouping for the tool list, mirroring the section comments
 * in `Backend/mcp.py` (the MCP source of truth). This is UI
 * organization, NOT backend metadata — the API returns a flat tool list.
 * Any future tool outside these groups falls back to "Other tools", so the
 * page stays truthful if mcp.py grows.
 */
const TOOL_GROUPS: { label: string; names: readonly string[] }[] = [
  { label: "Job discovery", names: ["list_jobs", "search_jobs", "get_job"] },
  { label: "Job status", names: ["mark_job_applied", "mark_job_walkin"] },
  { label: "Statistics", names: ["get_job_statistics"] },
  {
    label: "Scraper worker",
    names: ["start_job_scraper", "get_worker_summary", "get_worker_runs"],
  },
  {
    label: "Job intelligence",
    names: [
      "get_pending_job_analysis",
      "submit_job_analysis",
      "get_job_analysis_status",
    ],
  },
];

const KNOWN_NAMES = new Set<string>(
  TOOL_GROUPS.flatMap((g) => g.names as readonly string[]),
);

export interface McpToolGroup {
  label: string;
  tools: McpToolInfo[];
}

export function groupMcpTools(tools: McpToolInfo[]): McpToolGroup[] {
  const byName = new Map(tools.map((t) => [t.name, t]));
  const groups = TOOL_GROUPS.flatMap((g) => {
    const found = g.names
      .map((n) => byName.get(n))
      .filter((t): t is McpToolInfo => t !== undefined);
    return found.length > 0 ? [{ label: g.label, tools: found }] : [];
  });
  const other = tools.filter((t) => !KNOWN_NAMES.has(t.name));
  if (other.length > 0) groups.push({ label: "Other tools", tools: other });
  return groups;
}

/** First paragraph of the backend docstring, whitespace-collapsed. */
export function toolSummary(tool: McpToolInfo): string {
  const first = tool.description.split(/\n\s*\n/, 1)[0] ?? tool.description;
  return first.replace(/\s+/g, " ").trim() || "No description provided.";
}
