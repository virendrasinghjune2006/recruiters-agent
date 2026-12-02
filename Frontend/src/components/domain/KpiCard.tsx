import type { ReactNode } from "react";

/**
 * KPI card — planar surface, 1px hairline, uppercase micro-label, tabular
 * big number, optional sparkline/trend slot.
 */
export function KpiCard({
  label,
  value,
  hint,
  accent,
  footer,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  accent?: "brand" | "success" | "processing" | "failed" | "walkin";
  footer?: ReactNode;
}) {
  const accentCls =
    accent === "success"
      ? "text-success"
      : accent === "processing"
        ? "text-processing"
        : accent === "failed"
          ? "text-failed"
          : accent === "walkin"
            ? "text-walkin"
            : accent === "brand"
              ? "text-brand-hover"
              : "text-ink";

  return (
    <div className="rounded-lg border border-hairline bg-surface p-5">
      <p className="microcaps">{label}</p>
      <p
        className={`mt-2 text-[28px] font-semibold leading-9 tracking-[-0.02em] tabular-nums ${accentCls}`}
      >
        {value}
      </p>
      {hint ? <p className="mt-1 text-[12px] text-text-muted">{hint}</p> : null}
      {footer ? <div className="mt-3">{footer}</div> : null}
    </div>
  );
}
