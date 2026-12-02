import type { ReactNode } from "react";

/**
 * ChartCard — hairline planar card with microcaps title and a slot for a
 * minimal SVG visualization. Charts stay geometry-only: bars/lines/donut
 * drawn from real data, brand or semantic colors only.
 */
export function ChartCard({
  title,
  subtitle,
  actions,
  children,
  className = "",
}: {
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-lg border border-hairline bg-surface p-5 ${className}`}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-[14px] font-semibold text-ink">{title}</h2>
          {subtitle ? (
            <p className="mt-0.5 text-[12px] text-text-muted">{subtitle}</p>
          ) : null}
        </div>
        {actions ? <div className="shrink-0">{actions}</div> : null}
      </div>
      {children}
    </section>
  );
}
