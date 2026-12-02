import { ChartCard } from "../../components/domain/ChartCard";
import { durationBetween, relativeTime } from "../../lib/format/format";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { JdAvailabilityRow } from "../../types/analysis";
import type { AnalysisRun } from "../../types/analysis";

/** JD availability (§15) — honest table from the dashboard aggregate. */
export function JdAvailabilityCard({
  data,
}: {
  data: {
    with_jd: number;
    partial_jd: number;
    without_jd: number;
    full_min_chars: number;
    by_platform: JdAvailabilityRow[];
  };
}) {
  return (
    <ChartCard
      title="JD availability"
      subtitle={`Full JD ≥ ${data.full_min_chars} chars stored; below that counts as partial`}
    >
      <div className="grid grid-cols-3 gap-3">
        {(
          [
            ["With JD", data.with_jd, "text-success"],
            ["Partial JD", data.partial_jd, "text-processing"],
            ["No JD", data.without_jd, "text-failed"],
          ] as const
        ).map(([label, value, color]) => (
          <div
            key={label}
            className="rounded-md border border-hairline bg-canvas/60 px-3 py-2.5"
          >
            <p className="microcaps">{label}</p>
            <p className={`mt-1 text-[20px] font-semibold tabular-nums ${color}`}>
              {value}
            </p>
          </div>
        ))}
      </div>

      {data.by_platform.length > 0 ? (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[360px] border-collapse text-left text-[12px]">
            <thead>
              <tr className="border-b border-hairline">
                <th scope="col" className="microcaps px-2 py-2">Platform</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">With JD</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">Partial</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">No JD</th>
              </tr>
            </thead>
            <tbody>
              {data.by_platform.map((row) => (
                <tr key={row.source} className="border-b border-hairline last:border-b-0">
                  <td className="px-2 py-2 font-medium text-ink">{row.source}</td>
                  <td className="px-2 py-2 text-right tabular-nums text-text-secondary">{row.with_jd}</td>
                  <td className="px-2 py-2 text-right tabular-nums text-text-secondary">{row.partial_jd}</td>
                  <td className="px-2 py-2 text-right tabular-nums text-text-secondary">{row.without_jd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </ChartCard>
  );
}

/** Run history (§19) with expandable error/diagnostic detail. */
export function RunHistoryCard({
  runs,
  emptyText = "No analyzer runs yet. Run the analyzer to begin collecting intelligence metrics.",
}: {
  runs: AnalysisRun[];
  emptyText?: string;
}) {
  return (
    <ChartCard title="Run history" subtitle="Recent JD Analyzer runs, newest first">
      {runs.length === 0 ? (
        <p className="text-[12px] text-text-muted">{emptyText}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-left text-[12px]">
            <thead>
              <tr className="border-b border-hairline">
                <th scope="col" className="microcaps px-2 py-2">Run</th>
                <th scope="col" className="microcaps px-2 py-2">Started</th>
                <th scope="col" className="microcaps px-2 py-2">Status</th>
                <th scope="col" className="microcaps px-2 py-2">Filter</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">Selected</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">Completed</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">Failed</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">No JD</th>
                <th scope="col" className="microcaps px-2 py-2 text-right">Duration</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => (
                <RunRow key={run.run_id} run={run} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </ChartCard>
  );
}

function RunRow({ run }: { run: AnalysisRun }) {
  return (
    <tr className="border-b border-hairline last:border-b-0 align-top">
      <td className="px-2 py-2.5">
        <span className="font-medium tabular-nums text-ink">#{run.run_id}</span>
      </td>
      <td className="px-2 py-2.5 text-text-secondary">
        {relativeTime(run.started_at) ?? "—"}
      </td>
      <td className="px-2 py-2.5">
        <StatusBadge status={run.status} size="sm" />
      </td>
      <td className="px-2 py-2.5 text-text-secondary">
        {run.date_filter ?? "all"}
      </td>
      <td className="px-2 py-2.5 text-right tabular-nums text-text-secondary">{run.jobs_selected}</td>
      <td className="px-2 py-2.5 text-right tabular-nums text-success">{run.jobs_analyzed}</td>
      <td className={`px-2 py-2.5 text-right tabular-nums ${run.jobs_failed > 0 ? "text-failed" : "text-text-secondary"}`}>
        {run.jobs_failed}
      </td>
      <td className="px-2 py-2.5 text-right tabular-nums text-text-secondary">{run.jobs_no_jd}</td>
      <td className="px-2 py-2.5 text-right tabular-nums text-text-secondary">
        {durationBetween(run.started_at, run.finished_at)}
      </td>
    </tr>
  );
}
