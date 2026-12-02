import { useState } from "react";
import { Copy, Megaphone, Trash2 } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { useToast } from "../../components/ui/Toast";
import { Skeleton } from "../../components/ui/Skeleton";
import { EmptyState, ErrorState } from "../../components/domain/States";
import type { ApiError } from "../../lib/api/http";
import { copyText } from "../../lib/copy";
import { formatDate } from "../../lib/format/format";
import {
  useCreateInviteMutation,
  useDeleteInviteMutation,
  useInvites,
} from "../../hooks/queries";
import { useAuth } from "../../app/AuthContext";
import { Card } from "./SettingsCard";

/**
 * Admin invitation management (plan decision: invite links for new
 * accounts; the FIRST admin is bootstrapped by create_admin.py).
 *
 * The raw invitation token is shown ONCE — same honesty rule as MCP
 * tokens (the backend stores only its hash).
 */
export function InvitesCard() {
  const { user } = useAuth();
  const isAdmin = user?.is_admin ?? false;
  const invites = useInvites(isAdmin);
  const toast = useToast();
  const createMutation = useCreateInviteMutation();
  const revokeMutation = useDeleteInviteMutation();

  const [email, setEmail] = useState("");

  if (!isAdmin) return null;

  const onCreate = (event: React.FormEvent) => {
    event.preventDefault();
    createMutation.mutate(
      email.trim() ? { email: email.trim() } : {},
      {
        onSuccess: () => {
          setEmail("");
          toast("Invitation created — copy the link now, it is shown once");
        },
        onError: (error) => toast((error as ApiError).message, "error"),
      },
    );
  };

  const onRevoke = (id: number) => {
    revokeMutation.mutate(id, {
      onSuccess: () => toast("Invitation revoked"),
      onError: (error) => toast((error as ApiError).message, "error"),
    });
  };

  const inviteUrl = (token: string) =>
    `${window.location.origin}/register?token=${encodeURIComponent(token)}`;

  return (
    <Card label="Invitations (admin)">
      <form onSubmit={onCreate} className="flex flex-wrap items-end gap-3">
        <div className="w-full sm:w-64">
          <label htmlFor="invite-email" className="mb-1.5 block text-[13px] font-medium text-ink">
            Email <span className="font-normal text-text-muted">(optional — binds the invite)</span>
          </label>
          <Input
            id="invite-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Who should be invited"
          />
        </div>
        <Button type="submit" variant="primary" icon={<Megaphone size={15} />} loading={createMutation.isPending}>
          Create invitation
        </Button>
      </form>

      {createMutation.data?.invite_token ? (
        <div className="mt-4 rounded-md border border-failed bg-canvas px-3 py-3">
          <p className="microcaps">New invitation — shown once</p>
          <p className="mt-1 text-[12px] text-text-muted">
            Send this link; it expires{" "}
            {createMutation.data?.expires_in_hours ?? 72} hours after issue.
            The backend stores only its hash.
          </p>
          <div className="mt-2.5 w-full">
            <input
              readOnly
              value={inviteUrl(createMutation.data.invite_token)}
              aria-label="Invitation link (one-time display)"
              onFocus={(e) => e.currentTarget.select()}
              className="w-full rounded-md border border-hairline bg-surface px-2.5 py-1.5 font-mono text-[12px] text-ink outline-none focus:border-brand"
            />
          </div>
          <div className="mt-2.5 flex gap-2">
            <Button
              variant="primary"
              size="sm"
              onClick={() =>
                void copyText(inviteUrl(createMutation.data!.invite_token!)).then((ok) =>
                  ok
                    ? toast("Invite link copied")
                    : toast("Clipboard unavailable — copy manually", "error"),
                )
              }
              icon={<Copy size={14} aria-hidden="true" />}
            >
              Copy link
            </Button>
          </div>
        </div>
      ) : null}

      <div className="mt-5">
        {invites.isError && !invites.data ? (
          <ErrorState
            title="Can't load invitations"
            message={(invites.error as ApiError).message}
            onRetry={() => void invites.refetch()}
            retrying={invites.isRefetching}
          />
        ) : invites.isPending ? (
          <Skeleton className="h-16 w-full" />
        ) : (invites.data?.items.length ?? 0) === 0 ? (
          <EmptyState
            title="No invitations yet"
            description="Create one above to grant someone workspace access."
          />
        ) : (
          <ul className="divide-y divide-hairline rounded-md border border-hairline">
            {invites.data!.items.map((invite) => (
              <li key={invite.id} className="flex items-center gap-3 px-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium text-ink">
                    {invite.invite_email ?? "Open invitation (any email)"}
                  </p>
                  <p className="text-[11px] text-text-muted">
                    Created {formatDate(invite.created_at)}
                    {invite.expires_at ? ` · Expires ${formatDate(invite.expires_at)}` : ""} ·{" "}
                    {invite.revoked ? "Used or revoked" : "Active"}
                  </p>
                </div>
                {!invite.revoked ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={<Trash2 size={14} aria-hidden="true" />}
                    onClick={() => onRevoke(invite.id)}
                    disabled={revokeMutation.isPending}
                    aria-label={`Revoke invitation for ${invite.invite_email ?? "open invite"}`}
                  >
                    Revoke
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
