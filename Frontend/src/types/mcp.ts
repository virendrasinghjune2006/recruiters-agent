/**
 * Mirrors the `GET /mcp/servers` schema (Docs/api/api-contract.md §11b).
 * Backend introspects the live MCPServer in `Backend/mcp.py` —
 * names, descriptions and tools are exactly what MCP clients discover.
 */

export interface McpToolInfo {
  name: string;
  /** Full docstring description (multi-line); UI renders the first paragraph. */
  description: string;
  param_count: number;
  required_params: string[];
}

export interface McpServerInfo {
  name: string;
  description: string | null;
  /** Server instructions handed to LLM clients during `initialize`. */
  instructions: string | null;
  transport: string;
  /** e.g. "/mcp" — joined with the configured base URL when displayed. */
  endpoint_path: string;
  tools_count: number;
  tools: McpToolInfo[];
}

export interface McpServersResponse {
  servers: McpServerInfo[];
}
