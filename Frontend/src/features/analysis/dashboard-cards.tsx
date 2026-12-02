import { KpiCard } from "../../components/domain/KpiCard";
import { ChartCard } from "../../components/domain/ChartCard";
import type { AnalysisDashboard } from "../../types/analysis";

/** Run metrics + job-analysis KPIs (§12), all backend-computed values. */
export function RunMetricCards({ data }: { data: AnalysisDashboard }) {
  const r = data.runs;
  return (
    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      <KpiCard
        label="Total runs"
        value={r.total_runs}
        hint={
          r.avg_duration_seconds !== null
            ? `avg duration ${r.avg_duration_seconds}s`
            : "no completed run durations yet"
        }
      />
      <KpiCard
        label="Jobs analyzed"
        value={r.jobs_analyzed_total}
        accent="success"
        hint={
          r.avg_jobs_per_run !== null ? `avg ${r.avg_jobs_per_run} / run` : undefined
        }
      />
      <KpiCard
        label="Failed analyses"
        value={r.jobs_failed_total}
        accent={r.jobs_failed_total > 0 ? "failed" : undefined}
        hint={
          r.success_rate !== null
            ? `success rate ${Math.round(r.success_rate * 100)}%`
            : "no attempts recorded yet"
        }
      />
      <KpiCard
        label="Batches processed"
        value={r.batches_processed_total}
        hint={
          r.avg_batch_size !== null ? `avg batch size ${r.avg_batch_size}` : "—"
        }
      />
    </div>
  );
}

export function JobMetricCards({ data }: { data: AnalysisDashboard }) {
  const j = data.jobs;
  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
      <KpiCard label="Total jobs" value={j.total} />
      <KpiCard label="Pending" value={j.pending} />
      <KpiCard label="Processing" value={j.processing} accent="processing" />
      <KpiCard
        label="Completed"
        value={j.completed}
        accent="success"
        hint={`today ${j.analyzed_today} · 7d ${j.analyzed_last_7_days}`}
      />
      <KpiCard
        label="Failed"
        value={j.failed}
        accent={j.failed > 0 ? "failed" : undefined}
      />
      <KpiCard label="No JD" value={j.no_jd} />
    </div>
  );
}

/** Horizontal bar list (categories §13 / platforms §14) from real counts. */
export function BreakdownBars({
  title,
  subtitle,
  rows,
  emptyText,
}: {
  title: string;
  subtitle?: string;
  rows: { label: string; count: number }[];
  emptyText: string;
}) {
  const max = rows.reduce((m, r) => Math.max(m, r.count), 0);

  return (
    <ChartCard title={title} subtitle={subtitle}>
      {rows.length === 0 ? (
        <p className="text-[12px] text-text-muted">{emptyText}</p>
      ) : (
        <ul className="space-y-2.5">
          {rows.map((row) => (
            <li key={row.label}>
              <div className="flex items-baseline justify-between text-[12px]">
                <span className="truncate font-medium text-ink">
                  {row.label}
                </span>
                <span className="tabular-nums text-text-secondary">
                  {row.count}
                </span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-surface-alt">
                <div
                  className="h-full rounded-full bg-brand-secondary"
                  style={{ width: `${Math.max(2, (row.count / max) * 100)}%` }}
                  role="presentation"
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </ChartCard>
  );
}
