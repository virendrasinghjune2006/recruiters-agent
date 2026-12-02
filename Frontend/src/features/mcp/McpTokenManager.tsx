import { useState } from "react";
import { KeyRound, Plus, Trash2 } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { useToast } from "../../components/ui/Toast";
import { Skeleton } from "../../components/ui/Skeleton";
import { EmptyState, ErrorState } from "../../components/domain/States";
import { InfoStrip } from "../../components/ui/Controls";
import type { ApiError } from "../../lib/api/http";
import { copyText } from "../../lib/copy";
import { formatDate } from "../../lib/format/format";
import {
  useCreateMcpTokenMutation,
  useMcpTokens,
  useRevokeMcpTokenMutation,
} from "../../hooks/queries";
import type { AuthTokenInfo } from "../../lib/api/auth";

/**
 * MCP personal access token management (plan §6). Tokens authenticate
 * MCP clients (e.g. opencode) via `Authorization: Bearer mcp_…`.
 *
 * Honesty rules: the raw token is shown ONCE after creation and MUST
 * be copied in that moment — the backend stores only its SHA-256 hash,
 * so "copy later" is impossible, and the UI never pretends otherwise.
 */
export function McpTokenManager() {
  const tokens = useMcpTokens();
  const toast = useToast();
  const createMutation = useCreateMcpTokenMutation();
  const revokeMutation = useRevokeMcpTokenMutation();

  const [name, setName] = useState("");
  const [expiresInDays, setExpiresInDays] = useState("");

  const created = createMutation.data?.mcp_token ?? null;

  const onCreate = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    const days = expiresInDays.trim() ? Number(expiresInDays) : undefined;
    createMutation.mutate(
      { name: name.trim(), expires_in_days: days },
      {
        onSuccess: () => {
          setName("");
          setExpiresInDays("");
          toast("MCP token created — copy it now, it is shown once");
        },
        onError: (error) => toast((error as ApiError).message, "error"),
      },
    );
  };

  const onRevoke = (id: number) => {
    revokeMutation.mutate(id, {
      onSuccess: () => toast("Token revoked — clients using it will get 401"),
      onError: (error) => toast((error as ApiError).message, "error"),
    });
  };

  return (
    <section
      className="mt-8 rounded-lg border border-hairline bg-surface p-5"
      aria-labelledby="mcp-token-manager-heading"
    >
      <div className="mb-4 flex items-center gap-2">
        <KeyRound size={16} className="text-brand" aria-hidden="true" />
        <h2 id="mcp-token-manager-heading" className="text-[14px] font-semibold text-ink">
          Personal access tokens
        </h2>
      </div>

      <InfoStrip>
        MCP clients authenticate with a personal token:{" "}
        <code>Authorization: Bearer mcp_…</code>. Tokens are stored
        hashed, shown once, and can be revoked at any time.
      </InfoStrip>

      <div className="mt-3 rounded-md border border-hairline bg-canvas px-3 py-3">
        <p className="microcaps">How to connect an agent</p>
        <ol className="mt-2 grid gap-1.5 text-[12px] leading-[18px] text-text-secondary sm:grid-cols-2">
          <li>
            <span className="font-medium text-ink">1 · Generate</span> — create a personal token
            above (name it after the agent, e.g. “opencode”).
          </li>
          <li>
            <span className="font-medium text-ink">2 · Copy</span> — copy it immediately; it is shown
            once only.
          </li>
          <li>
            <span className="font-medium text-ink">3 · Configure</span> — in the agent, add the MCP
            endpoint with the header:
            <code className="mt-0.5 block overflow-x-auto rounded bg-surface px-2 py-1 font-mono text-[11px] text-ink">
              {`Authorization: Bearer mcp_…`}
            </code>
          </li>
          <li>
            <span className="font-medium text-ink">4 · Test</span> — call <code>list_jobs</code> on the
            agent to confirm the token works.
          </li>
        </ol>
      </div>

      <form onSubmit={onCreate} className="mt-4 flex flex-wrap items-end gap-3">
        <div className="w-full sm:w-64">
          <label htmlFor="mcp-token-name" className="mb-1.5 block text-[13px] font-medium text-ink">
            Token name
          </label>
          <Input
            id="mcp-token-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="opencode laptop"
            required
            maxLength={200}
          />
        </div>
        <div className="w-full sm:w-40">
          <label htmlFor="mcp-token-days" className="mb-1.5 block text-[13px] font-medium text-ink">
            Expires in days <span className="font-normal text-text-muted">(optional)</span>
          </label>
          <Input
            id="mcp-token-days"
            type="number"
            min={1}
            max={3650}
            value={expiresInDays}
            onChange={(e) => setExpiresInDays(e.target.value)}
            placeholder="None"
          />
        </div>
        <Button type="submit" variant="primary" icon={<Plus size={15} />} loading={createMutation.isPending}>
          Create token
        </Button>
      </form>

      {created ? <OneTimeToken well={created} tokenName={createMutation.data?.name ?? ""} /> : null}

      <div className="mt-6">
        <TokenList tokens={tokens} onRevoke={onRevoke} revoking={revokeMutation.isPending} />
      </div>
    </section>
  );
}

/**
 * One-time display (plan §6: copy button + single-show warning).
 */
function OneTimeToken({ well, tokenName }: { well: string; tokenName: string }) {
  const toast = useToast();
  const [dismissed, setDismissed] = useState(false);

  if (dismissed) {
    return (
      <p className="mt-4 rounded-md border border-hairline bg-canvas px-3 py-2.5 text-[13px] text-text-muted">
        Token hidden. If it was not copied, create a new one — it cannot be
        shown again.
      </p>
    );
  }

  return (
    <div className="mt-4 rounded-md border border-failed bg-canvas px-3 py-3">
      <p className="microcaps">New MCP token — shown once</p>
      <p className="mt-1 text-[12px] text-text-muted">
        <span className="font-medium text-ink">{tokenName}</span> · copy it
        now; this screen will never show it again.
      </p>
      <div className="mt-2.5 w-full">
        <input
          readOnly
          value={well}
          aria-label="MCP access token (one-time display)"
          onFocus={(e) => e.currentTarget.select()}
          className="w-full rounded-md border border-hairline bg-surface px-2.5 py-1.5 font-mono text-[12px] text-ink outline-none focus:border-brand"
        />
      </div>
      <div className="mt-2.5 flex gap-2">
        <Button
          variant="primary"
          size="sm"
          icon={<Plus size={14} aria-hidden="true" />}
          onClick={() =>
            void copyText(well).then((ok) =>
              ok
                ? toast("Token copied to clipboard")
                : toast("Clipboard unavailable — copy it manually from the field above", "error"),
            )
          }
        >
          Copy token
        </Button>
        <Button variant="ghost" size="sm" onClick={() => setDismissed(true)}>
          Hide token
        </Button>
      </div>
    </div>
  );
}

function TokenList({
  tokens,
  onRevoke,
  revoking,
}: {
  tokens: ReturnType<typeof useMcpTokens>;
  onRevoke: (id: number) => void;
  revoking: boolean;
}) {
  if (tokens.isError && !tokens.data) {
    return (
      <ErrorState
        title="Can't load your MCP tokens"
        message={(tokens.error as ApiError).message}
        onRetry={() => void tokens.refetch()}
        retrying={tokens.isRefetching}
      />
    );
  }
  if (tokens.isPending) {
    return <Skeleton className="h-16 w-full" />;
  }
  const items = tokens.data.items;
  if (items.length === 0) {
    return (
      <EmptyState
        title="No personal access tokens yet"
        description="Create one above to connect an MCP client such as opencode."
      />
    );
  }

  return (
    <ul className="divide-y divide-hairline rounded-md border border-hairline">
      {items.map((token: AuthTokenInfo) => (
        <li key={token.id} className="flex items-center gap-3 px-3 py-2.5">
          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-medium text-ink">
              {token.name ?? "Unnamed token"}
            </p>
            <p className="text-[11px] text-text-muted">
              Created {formatDate(token.created_at)} ·{" "}
              {token.last_used_at
                ? `Last used ${formatDate(token.last_used_at)}`
                : "Never used"}{" "}
              {token.expires_at ? `· Expires ${formatDate(token.expires_at)}` : ""}
            </p>
          </div>
          {token.revoked ? (
            <span className="rounded-full bg-surface-alt px-2 py-0.5 text-[11px] font-medium text-text-muted">
              Revoked
            </span>
          ) : (
            <Button
              variant="ghost"
              size="sm"
              icon={<Trash2 size={14} aria-hidden="true" />}
              onClick={() => onRevoke(token.id)}
              disabled={revoking}
              aria-label={`Revoke token ${token.name ?? ""}`}
            >
              Revoke
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}
