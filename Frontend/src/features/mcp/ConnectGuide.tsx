import { MCP_URL } from "../../config/api";

const STEPS: [string, string][] = [
  ["Copy the MCP endpoint URL", "Use the endpoint provided above — it serves this workspace live."],
  [
    "Add it to your MCP-compatible AI client as a remote server",
    "Pick the Streamable HTTP transport and add a personal access token header (create one below): Authorization: Bearer mcp_…",
  ],
  [
    "Start a chat — tools are discovered automatically",
    "The client connects, lists these tools, and can operate JobLens through them.",
  ],
];

/**
 * Contextual help (§7): explains what the copied URL is for without
 * claiming support for specific third-party clients. The JSON block is a
 * clearly-labeled generic example, not a promise about any client's config.
 */
export function ConnectGuide() {
  return (
    <section className="rounded-lg border border-hairline bg-surface px-5 py-4">
      <h2 className="text-[14px] font-semibold text-ink">Connect a client</h2>
      <ol className="mt-3 grid gap-2.5 md:grid-cols-3">
        {STEPS.map(([title, body], i) => (
          <li key={title} className="flex items-start gap-2.5">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-surface-alt text-[11px] font-semibold tabular-nums text-brand"
              aria-hidden="true"
            >
              {String(i + 1).padStart(2, "0")}
            </span>
            <div className="min-w-0">
              <p className="text-[13px] font-medium leading-5 text-ink">{title}</p>
              <p className="mt-0.5 text-[12px] leading-[18px] text-text-muted">{body}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-4 rounded-md border border-hairline bg-surface-alt px-3.5 py-3">
        <p className="microcaps text-text-muted">
          Example · shape varies by client
        </p>
        <pre className="mt-1.5 overflow-x-auto font-mono text-[12px] leading-5 text-ink">
{`{
  "mcpServers": {
    "JobLens": {
      "url": "${MCP_URL}",
      "headers": {
        "Authorization": "Bearer mcp_YOUR_WORKSPACE_TOKEN"
      }
    }
  }
}`}
        </pre>
      </div>
      <p className="mt-3 text-[11px] text-text-muted">
        Endpoint is derived from configuration — <code>VITE_MCP_URL</code> /{" "}
        <code>VITE_API_BASE_URL</code> in <code>src/config/api.ts</code>.
      </p>
    </section>
  );
}
