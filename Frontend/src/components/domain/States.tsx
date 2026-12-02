import { AlertCircle, Database } from "lucide-react";
import type { ReactNode } from "react";

/** Empty state — calm planar illustration block + guidance + CTA. */
export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description: string;
  icon?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-hairline bg-surface px-6 py-16 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-surface-alt text-text-muted">
        {icon ?? <Database size={20} aria-hidden="true" />}
      </div>
      <h3 className="mt-4 text-[15px] font-semibold text-ink">{title}</h3>
      <p className="mt-1 max-w-sm text-[13px] leading-5 text-text-secondary">{description}</p>
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  );
}

/** Error state — used for failed/HTTP/network with optional retry. */
export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
  retrying,
}: {
  title?: string;
  message: ReactNode;
  onRetry?: () => void;
  retrying?: boolean;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-hairline bg-surface px-6 py-16 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-failed-soft text-failed">
        <AlertCircle size={20} aria-hidden="true" />
      </div>
      <h3 className="mt-4 text-[15px] font-semibold text-ink">{title}</h3>
      <p className="mt-1 max-w-sm text-[13px] leading-5 text-text-secondary">{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          disabled={retrying}
          className="mt-5 inline-flex h-9 items-center rounded-md border border-hairline bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-canvas disabled:opacity-40"
        >
          {retrying ? "Retrying…" : "Try again"}
        </button>
      ) : null}
    </div>
  );
}
