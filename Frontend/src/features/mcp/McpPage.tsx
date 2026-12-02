import { Activity } from "lucide-react";
import { PageHeader } from "../../components/domain/PageHeader";
import { EmptyState, ErrorState } from "../../components/domain/States";
import { Skeleton } from "../../components/ui/Skeleton";
import { InfoStrip } from "../../components/ui/Controls";
import { useMcpServers } from "../../hooks/queries";
import type { ApiError } from "../../lib/api/http";
import { ConnectGuide } from "./ConnectGuide";
import { McpServerCard } from "./McpServerCard";
import { McpTokenManager } from "./McpTokenManager";

/**
 * MCP Servers (§5–§9): discover the MCP servers JobLens exposes, inspect
 * their real tools, and copy the real endpoint URL into an external
 * MCP-compatible client. JobLens is NOT an MCP client itself — it describes
 * and shares the servers it *serves*.
 */
export default function McpPage() {
  const servers = useMcpServers();
  const list = servers.data?.servers ?? [];

  return (
    <div className="animate-page max-w-5xl">
      <PageHeader
        title="MCP Servers"
        subtitle="Connect JobLens to your AI tools. Copy an MCP endpoint into any MCP-compatible AI client as a remote server."
      />

      <div className="mb-5">
        <InfoStrip icon={<Activity size={15} className="mt-0.5 shrink-0 text-brand" aria-hidden="true" />}>
          MCP servers let an AI assistant read and operate this workspace —
          search jobs, submit job analyses, track scraper runs — as standard
          tools.
        </InfoStrip>
      </div>

      {servers.isError && !servers.data ? (
        <ErrorState
          title="Can't reach the MCP metadata"
          message={
            (servers.error as ApiError).message ||
            "The backend didn't describe its MCP servers."
          }
          onRetry={() => void servers.refetch()}
          retrying={servers.isRefetching}
        />
      ) : servers.isPending ? (
        <div className="rounded-lg border border-hairline bg-surface px-5 py-5">
          <div className="flex items-center gap-3">
            <Skeleton className="h-10 w-10 rounded-lg" />
            <Skeleton className="h-5 w-40" />
          </div>
          <Skeleton className="mt-4 h-12 w-full" />
          <div className="mt-4 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-16 rounded-md" />
            ))}
          </div>
        </div>
      ) : list.length === 0 ? (
        <EmptyState
          title="No MCP servers are exposed yet"
          description="The backend didn't report any MCP servers. Register one in Backend/mcp.py and it will appear here with its real tools."
        />
      ) : (
        <div className="space-y-4">
          {list.map((server) => (
            <McpServerCard key={server.name} server={server} />
          ))}
        </div>
      )}

      {/* Contextual help stays available even when the backend is down —
          it derives from config, not from the query. */}
      <div className="mt-4">
        <ConnectGuide />
      </div>

      <McpTokenManager />
    </div>
  );
}
