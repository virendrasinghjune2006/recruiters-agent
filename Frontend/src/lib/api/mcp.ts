import type { McpServersResponse } from "../../types/mcp";
import { apiFetch } from "./http";

/**
 * Describes the MCP server(s) exposed by the backend.
 * Read-only metadata — the MCP protocol surface itself (`POST /mcp`)
 * is NOT a REST API and must stay out of the frontend (contract §11b).
 */
export function getMcpServers(): Promise<McpServersResponse> {
  return apiFetch<McpServersResponse>("/mcp/servers");
}
