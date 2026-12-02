import type { ReactNode } from "react";

/** Single key–value row (label left, value right, hairline separated). */
export function MetadataRow({
  label,
  value,
}: {
  label: string;
  value: ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-hairline py-2.5 last:border-b-0">
      <span className="text-[13px] text-text-secondary">{label}</span>
      <span className="text-right text-[13px] font-medium text-ink">{value ?? "—"}</span>
    </div>
  );
}

/** Metadata grid — pairs of rows in two columns on desktop. */
export function MetadataGrid({
  children,
  cols = 2,
}: {
  children: ReactNode;
  cols?: 1 | 2;
}) {
  return (
    <div className={`grid gap-x-8 ${cols === 2 ? "sm:grid-cols-2" : ""}`}>{children}</div>
  );
}

/** Null-safe plain text display value. */
export function display(value: string | number | boolean | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}
