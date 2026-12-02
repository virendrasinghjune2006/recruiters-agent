import type { AnalysisStatus } from "../../types/job";
import type { WorkerRunStatus } from "../../types/worker";

/** Semantic status system — colors never come from the brand palette. */const STATUS_STYLES = {
  pending: "bg-pending-soft text-pending",
  processing: "bg-processing-soft text-processing",
  completed: "bg-success-soft text-success",
  failed: "bg-failed-soft text-failed",
  applied: "bg-success-soft text-success",
  walkin: "bg-walkin-soft text-walkin",
  running: "bg-processing-soft text-processing",
  no_jd: "bg-surface-alt text-text-muted",
  loading: "bg-surface-alt text-text-muted",
  not_interested: "bg-surface-alt text-text-muted",
} as const;

export type BadgeTone = keyof typeof STATUS_STYLES;

const DOTS: Partial<Record<BadgeTone, string>> = {
  pending: "bg-pending",
  processing: "bg-processing animate-dot-pulse",
  completed: "bg-success",
  failed: "bg-failed",
  applied: "bg-success",
  walkin: "bg-walkin",
  running: "bg-processing animate-dot-pulse",
  no_jd: "bg-text-muted",
  loading: "bg-text-muted",
  not_interested: "bg-text-muted",
};
export function StatusBadge({
  status,
  label,
  size = "md",
}: {
  status:
    | AnalysisStatus
    | WorkerRunStatus
    | "applied"
    | "walkin"
    | "loading"
    | "not_interested";
  label?: string;
  size?: "sm" | "md";
}) {
  const toneMap: Record<string, BadgeTone> = {
    pending: "pending",
    processing: "processing",
    completed: "completed",
    failed: "failed",
    applied: "applied",
    walkin: "walkin",
    running: "running",
    no_jd: "no_jd",
    loading: "loading",
    not_interested: "not_interested",
  };
  const tone = toneMap[status] ?? "pending";
  const normalizedLabel =
    label ??
    (status === "completed"
      ? "Completed"
      : status === "no_jd"
        ? "No JD"
        : status === "not_interested"
          ? "Not interested"
          : status.charAt(0).toUpperCase() + status.slice(1));
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 font-medium whitespace-nowrap ${
        STATUS_STYLES[tone]
      } ${size === "sm" ? "text-[11px] leading-4 py-0.5" : "text-[12px] leading-5 py-1"}`}
    >
      {DOTS[tone] ? (
        <span
          className={`h-1.5 w-1.5 rounded-full ${DOTS[tone]}`}
          aria-hidden="true"
        />
      ) : null}
      {normalizedLabel}
    </span>
  );
}
