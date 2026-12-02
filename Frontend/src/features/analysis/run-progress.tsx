import { StatusBadge } from "../../components/ui/StatusBadge";
import { durationBetween, relativeTime } from "../../lib/format/format";
import type { AnalysisRun } from "../../types/analysis";

/**
 * Live progress for the active analyzer run (§18) or the last-run
 * summary. Percent = finalized jobs (analyzed + failed + no_jd) out
 * of the jobs claimed so far — honest, backend-counted values only.
 */
export function RunProgressCard({ run }: { run: AnalysisRun | null }) {
  if (!run) {
    return (
      <section className="rounded-lg border border-hairline bg-surface p-5">
        <p className="microcaps">Analyzer status</p>
        <p className="mt-2 text-[13px] text-text-secondary">
          No analyzer runs yet.
        </p>
        <p className="mt-1 text-[12px] text-text-muted">
          Run the analyzer to begin collecting intelligence metrics.
        </p>
      </section>
    );
  }

  const running = run.status === "running";
  const finalized =
    run.jobs_analyzed + run.jobs_failed + run.jobs_no_jd;
  const percent =
    run.jobs_selected > 0
      ? Math.min(100, Math.round((finalized / run.jobs_selected) * 100))
      : 0;

  return (
    <section className="rounded-lg border border-hairline bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <StatusBadge status={run.status} />
          <span className="text-[13px] font-medium text-ink">
            Run #{run.run_id}
          </span>
          {run.date_filter ? (
            <span className="rounded-full bg-surface-alt px-2 py-0.5 text-[11px] text-text-secondary">
              {run.date_filter}
            </span>
          ) : null}
        </div>
        <span className="text-[12px] text-text-muted tabular-nums">
          Started {relativeTime(run.started_at) ?? "—"}
          {run.finished_at
            ? ` · finished ${relativeTime(run.finished_at) ?? ""}`
            : ""}
          {run.started_at
            ? ` · ${durationBetween(run.started_at, run.finished_at)}`
            : ""}
        </span>
      </div>

      {running ? (
        <div className="mt-4">
          <div className="flex items-baseline justify-between text-[12px] text-text-secondary">
            <span>
              {run.jobs_selected > 0
                ? `${finalized} of ${run.jobs_selected} claimed jobs finalized`
                : "Claiming the queue…"}
            </span>
            <span className="tabular-nums">{percent}%</span>
          </div>
          <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-surface-alt">
            <div
              className="h-full rounded-full bg-brand transition-[width] duration-500"
              style={{ width: `${percent}%` }}
              role="progressbar"
              aria-valuenow={percent}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Analysis progress"
            />
          </div>
        </div>
      ) : null}

      {run.error_message ? (
        <p className="mt-3 rounded-md bg-failed-soft px-3 py-2 text-[12px] leading-5 text-failed">
          {run.error_message}
        </p>
      ) : null}

      <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-[12px] sm:grid-cols-3 lg:grid-cols-6">
        {(
          [
            ["Jobs selected", run.jobs_selected],
            ["Completed", run.jobs_analyzed],
            ["Failed", run.jobs_failed],
            ["No JD", run.jobs_no_jd],
            ["Batches", run.batches_processed],
            ["Batch size", run.batch_size],
          ] as const
        ).map(([label, value]) => (
          <div key={label}>
            <dt className="microcaps">{label}</dt>
            <dd className="mt-1 text-[18px] font-semibold tabular-nums text-ink">
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/**
 * Small variant used inside metric bands — just the badge + one line.
 */
export function LastRunLine({ run }: { run: AnalysisRun | null }) {
  if (!run) return <span className="text-text-muted">—</span>;
  return (
    <span className="inline-flex items-center gap-2 text-[12px] text-text-secondary">
      <StatusBadge status={run.status} size="sm" />
      <span className="tabular-nums">
        #{run.run_id} · {relativeTime(run.started_at) ?? "—"}
        {run.started_at ? ` · ${durationBetween(run.started_at, run.finished_at)}` : ""}
      </span>
    </span>
  );
}
