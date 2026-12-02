import { Plug } from "lucide-react";
import type { McpServerInfo } from "../../types/mcp";
import { toolSummary, groupMcpTools, mcpEndpointUrl } from "./mcp-groups";
import { CopyMcpUrlButton } from "./CopyMcpUrlButton";

const TRANSPORT_LABEL: Record<string, string> = {
  "streamable-http": "Streamable HTTP",
  stdio: "stdio",
  sse: "SSE",
};

function transportLabel(transport: string): string {
  return TRANSPORT_LABEL[transport] ?? transport;
}

/** One MCP server card (Stitch: JobLens MCP Servers, harmonized + tokens). */
export function McpServerCard({ server }: { server: McpServerInfo }) {
  const endpointUrl = mcpEndpointUrl(server);
  const groups = groupMcpTools(server.tools);

  return (
    <article className="rounded-lg border border-hairline bg-surface">
      {/* Header */}
      <div className="flex flex-wrap items-start gap-3 border-b border-hairline px-5 py-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-surface-alt text-brand">
          <Plug size={18} aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1">
          <h2 className="text-[16px] font-semibold leading-5 tracking-[-0.01em] text-ink">
            {server.name}
          </h2>
          <p className="mt-1 text-[13px] leading-5 text-text-secondary">
            {server.description ?? "No description provided."}
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-alt px-2.5 py-1 text-[12px] font-medium text-ink">
          <span
            className="rounded-full border border-hairline bg-surface px-1.5 text-[11px] font-medium text-brand"
            aria-hidden="true"
          >
            {server.tools_count}
          </span>
          {server.tools_count === 1 ? "tool" : "tools"}
        </span>
      </div>

      {/* Facts — only values the backend actually describes (§34). */}
      <div className="flex flex-wrap items-center gap-2 px-5 py-3">
        <span className="rounded-md border border-hairline px-2 py-0.5 text-[11px] font-medium text-text-secondary">
          {transportLabel(server.transport)}
        </span>
        <span className="rounded-md border border-hairline px-2 py-0.5 text-[11px] font-medium text-text-secondary">
          JSON-RPC 2.0
        </span>
        <span className="text-[11px] text-text-muted">
          Protocol version is negotiated on connect.
        </span>
      </div>

      {/* Endpoint well + copy action */}
      <div className="border-t border-hairline px-5 py-4">
        <p className="microcaps" id={`mcp-endpoint-${server.name}`}>
          MCP endpoint
        </p>
        <div className="mt-2 flex flex-col gap-2.5 sm:flex-row sm:items-center">
          <div className="min-w-0 flex-1 rounded-md border border-hairline bg-canvas px-3 py-2.5">
            <code
              aria-labelledby={`mcp-endpoint-${server.name}`}
              className="block break-all font-mono text-[13px] leading-5 text-ink"
            >
              {endpointUrl}
            </code>
          </div>
          <CopyMcpUrlButton url={endpointUrl} />
        </div>
        <p className="mt-1.5 text-[11px] text-text-muted">
          Served by the JobLens backend — no credentials required.
        </p>
        {server.instructions ? (
          <details className="mt-3 rounded-md border border-hairline bg-canvas px-3 py-2.5">
            <summary className="cursor-pointer text-[12px] font-medium text-text-secondary">
              Server instructions (sent to AI clients on connect)
            </summary>
            <p className="mt-2 text-[12px] leading-[18px] text-text-muted">
              {server.instructions}
            </p>
          </details>
        ) : null}
      </div>

      {/* Tools (real tools/list inventory) */}
      <div className="border-t border-hairline px-5 py-4">
        <p className="microcaps">
          Tools · {server.tools_count} available
        </p>
        <div className="mt-3 space-y-4">
          {groups.map((group) => (
            <div key={group.label}>
              <p className="microcaps text-text-muted">{group.label}</p>
              <ul className="mt-2 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                {group.tools.map((tool) => (
                  <li
                    key={tool.name}
                    className="rounded-md border border-hairline bg-surface-alt px-3.5 py-3"
                  >
                    <p className="flex items-baseline justify-between gap-2">
                      <code className="truncate font-mono text-[12px] font-medium text-ink">
                        {tool.name}
                      </code>
                      <span className="shrink-0 text-[10px] tabular-nums text-text-muted">
                        {tool.param_count} params
                      </span>
                    </p>
                    <p className="mt-1 text-[12px] leading-[18px] text-text-muted">
                      {toolSummary(tool)}
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </article>
  );
}
