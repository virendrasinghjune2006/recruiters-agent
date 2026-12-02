import type { ReactNode } from "react";
import { Skeleton } from "../ui/Skeleton";

export interface Column<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  cell: (row: T) => ReactNode;
  /** Hide below lg when set (responsive tables keep critical columns). */
  hideBelowLg?: boolean;
}

/**
 * DataTable — hairline planar table with microcaps headers, tabular numerics.
 * On mobile, consumers should switch to a card layout instead (design rule),
 * so this component is only rendered at md+ by callers.
 */
export function DataTable<T>({
  columns,
  rows,
  isPending,
  skeletonRows = 6,
  emptyMessage = "Nothing here yet",
}: {
  columns: Column<T>[];
  rows: T[];
  isPending?: boolean;
  skeletonRows?: number;
  emptyMessage?: string;
}) {
  return (
    <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
      <table className="w-full min-w-[560px] border-collapse text-left">
        <thead>
          <tr className="border-b border-hairline bg-canvas/60">
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className={`microcaps px-4 py-2.5 ${c.align === "right" ? "text-right" : ""} ${
                  c.hideBelowLg ? "hidden lg:table-cell" : ""
                }`}
              >
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {isPending ? (
            Array.from({ length: skeletonRows }).map((_, i) => (
              <tr key={i} className="border-b border-hairline last:border-b-0">
                {columns.map((c) => (
                  <td
                    key={c.key}
                    className={`px-4 py-3 ${c.align === "right" ? "text-right" : ""} ${
                      c.hideBelowLg ? "hidden lg:table-cell" : ""
                    }`}
                  >
                    <Skeleton className="h-4 w-full max-w-32" />
                  </td>
                ))}
              </tr>
            ))
          ) : rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="px-4 py-10 text-center text-[13px] text-text-muted">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            rows.map((row, i) => (
              <tr
                key={i}
                className="border-b border-hairline transition-colors duration-(--motion-fast) last:border-b-0 hover:bg-surface-alt/60"
              >
                {columns.map((c) => (
                  <td
                    key={c.key}
                    className={`px-4 py-3 text-[13px] text-ink ${
                      c.align === "right" ? "text-right tabular-nums" : ""
                    } ${c.hideBelowLg ? "hidden lg:table-cell" : ""}`}
                  >
                    {c.cell(row)}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
