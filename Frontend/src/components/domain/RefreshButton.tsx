import { RefreshCw } from "lucide-react";
import { Button } from "../ui/Button";

/** "Refresh data" / per-screen refresh affordance. */
export function RefreshButton({
  onClick,
  refreshing,
  disabled,
  label = "Refresh data",
  lastCheckedLabel,
}: {
  onClick?: () => void;
  refreshing?: boolean;
  disabled?: boolean;
  label?: string;
  lastCheckedLabel?: string;
}) {
  return (
    <Button variant="secondary" icon={<RefreshCw size={15} aria-hidden="true" />} onClick={onClick} loading={refreshing} disabled={disabled}>
      {label}
      {lastCheckedLabel ? (
        <span className="ml-1 text-[12px] text-text-muted">{lastCheckedLabel}</span>
      ) : null}
    </Button>
  );
}

/** Compact "Live · updated Xm ago" chip used on operational screens. */
export function LiveChip({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-alt px-2.5 py-1 text-[11px] font-medium text-text-secondary">
      <span className="h-1.5 w-1.5 rounded-full bg-success animate-dot-pulse" aria-hidden="true" />
      {label}
    </span>
  );
}
