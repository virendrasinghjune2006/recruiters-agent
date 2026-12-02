import { Link } from "react-router-dom";
import { useState } from "react";
import { Activity, AlertCircle } from "lucide-react";
import { useJobStats, useAnalysisStats, useWorkerRuns } from "../../hooks/queries";
import { PageHeader } from "../../components/domain/PageHeader";
import { KpiCard } from "../../components/domain/KpiCard";
import { ChartCard } from "../../components/domain/ChartCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Skeleton } from "../../components/ui/Skeleton";
import { RefreshButton, LiveChip } from "../../components/domain/RefreshButton";
import { ErrorState } from "../../components/domain/States";
import { relativeTime } from "../../lib/format/format";
import { useAllJobs, countBy } from "./use-aggregates";
import { JobsOverTimeChart } from "./JobsOverTimeChart";

function recentSkeletonRow(key: number) {
  return (
    <li key={key} className="flex items-center justify-between border-b border-hairline px-1 py-3 last:border-b-0">
      <div className="space-y-1.5">
        <Skeleton className="h-3.5 w-44" />
        <Skeleton className="h-3 w-28" />
      </div>
      <Skeleton className="h-5 w-16 rounded-full" />
    </li>
  );
}

/** Overview dashboard (§24) — all numbers from real API/derived fields. */
export default function DashboardPage() {
  const jobsStats = useJobStats(true);
  const analysisStats = useAnalysisStats(true);
  const runs = useWorkerRuns(true);
  const aggregates = useAllJobs(true);

  const anyPending =
    jobsStats.isPending || analysisStats.isPending || aggregates.isPending;

  const lastRun = runs.data?.items[0];
  const [loadedAt] = useState(() => new Date().toISOString());

  return (
    <div className="animate-page">
      <PageHeader
        title="Overview"
        subtitle={
          anyPending ? (
            "Loading live data…"
          ) : (
            <>
              Live pipeline snapshot · loaded {relativeTime(loadedAt) ?? "just now"} · polling
              every 30s
            </>
          )
        }
        actions={
          <>
            <LiveChip label={lastRun ? `Worker ${lastRun.status}` : "Live"} />
            <RefreshButton
              refreshing={jobsStats.isFetching || analysisStats.isFetching}
              onClick={() => {
                void jobsStats.refetch();
                void analysisStats.refetch();
                void aggregates.refetch();
              }}
            />
          </>
        }
      />

      {(jobsStats.isError && !jobsStats.data) || (analysisStats.isError && !analysisStats.data) ? (
        <div className="mb-4">
          <ErrorState
            title="Can't reach the backend"
            message={
              (jobsStats.error as Error | null)?.message ??
              (analysisStats.error as Error | null)?.message ??
              "Unknown error"
            }
            onRetry={() => {
              void jobsStats.refetch();
              void analysisStats.refetch();
            }}
          />
        </div>
      ) : null}

      {/* KPI row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {[
          { label: "Total jobs", value: jobsStats.data?.total, hint: "jobs in workspace" },
          {
            label: "Applied",
            value: jobsStats.data?.applied,
            hint:
              (jobsStats.data?.applied_by_agent ?? 0) > 0 || (jobsStats.data?.applied_by_user ?? 0) > 0
                ? `by agent ${jobsStats.data?.applied_by_agent ?? 0} · by user ${jobsStats.data?.applied_by_user ?? 0}`
                : "marked by you",
          },
          { label: "Unapplied", value: jobsStats.data?.unapplied, hint: "still to triage" },
          { label: "Walk-ins", value: jobsStats.data?.walkins, hint: "noted walk-in events" },
          { label: "Pending analysis", value: analysisStats.data?.pending, hint: "queued for the analyzer" },
          { label: "Analyzed", value: analysisStats.data?.completed, hint: "intelligence ready" },
        ].map((k) => (
          <KpiCard key={k.label} label={k.label} value={anyPending ? "—" : (k.value ?? "—")} hint={k.hint} />
        ))}
      </div>

      {/* Status strip + facts */}
      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 rounded-lg border border-hairline bg-surface px-4 py-3 text-[12px] text-text-secondary">
        <span className="microcaps mb-0">Analysis queue</span>
        {analysisStats.data ? (
          <>
            <span className="inline-flex items-center gap-1.5">
              <StatusBadge status="processing" size="sm" /> {analysisStats.data.processing}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <StatusBadge status="failed" size="sm" /> {analysisStats.data.failed}
            </span>
          </>
        ) : (
          <span className="text-[12px] text-text-muted">—</span>
        )}
        <span className="ml-auto flex items-center gap-4">
          {runs.isError ? (
            <span className="inline-flex items-center gap-1.5 text-failed">
              <AlertCircle size={13} aria-hidden="true" /> Runs unavailable
            </span>
          ) : runs.isPending ? (
            <Skeleton className="h-3.5 w-28" />
          ) : lastRun ? (
            <>
              <span>
                Last run{" "}
                <StatusBadge status={lastRun.status} size="sm" />{" "}
                #{lastRun.id}
              </span>
              <span>{relativeTime(lastRun.started_at ?? null) ?? "—"}</span>
            </>
          ) : (
            <span>No scraper runs yet</span>
          )}
          <span className="tabular-nums">
            v{analysisStats.data?.analysis_version ?? "—"} · retries{" "}
            {analysisStats.data?.analysis_retries_configured ?? "—"}
          </span>
        </span>
      </div>

      {/* Analytics row */}
      <div className="mt-4 grid gap-4 lg:grid-cols-[3fr_2fr]">
        <JobsOverTimeChart jobs={aggregates.data} isPending={aggregates.isPending} />
        <ChartCard title="Analysis status" subtitle="GET /jobs/analysis/stats">
          {analysisStats.isPending ? (
            <Skeleton className="h-40 w-full" />
          ) : (
            <div className="animate-fade space-y-3 pt-2">
              {((
                [
                  ["completed", analysisStats.data?.completed],
                  ["pending", analysisStats.data?.pending],
                  ["processing", analysisStats.data?.processing],
                  ["failed", analysisStats.data?.failed],
                ] as const)
              ).map(([status, count]) => {
                const total =
                  (analysisStats.data?.pending ?? 0) +
                  (analysisStats.data?.processing ?? 0) +
                  (analysisStats.data?.completed ?? 0) +
                  (analysisStats.data?.failed ?? 0);
                const pct = total > 0 ? Math.round(((count ?? 0) / total) * 100) : 0;
                return (
                  <div key={status} className="flex items-center gap-3">
                    <span className="w-24 text-[12px] font-medium text-text-secondary capitalize">{status}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-alt">
                      <div
                        className={`h-full rounded-full ${status === "completed" ? "bg-success" : status === "pending" ? "bg-pending" : status === "processing" ? "bg-processing" : "bg-failed"}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <span className="w-16 text-right text-[12px] font-medium tabular-nums text-ink">
                      {count ?? 0} · {pct}%
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </ChartCard>
      </div>

      {/* Bottom row: Top skills + Recent jobs */}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <ChartCard
          title="Top skills"
          subtitle={`Frequency across analyzed jobs${aggregates.data ? ` · ${aggregates.data.length} jobs scanned` : ""}`}
        >
          {aggregates.isPending ? (
            <div className="space-y-2">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-3.5 w-full" />
              ))}
            </div>
          ) : aggregates.isError ? (
            <p className="py-6 text-center text-[13px] text-text-muted">Unable to load.</p>
          ) : (() => {
            const top = countBy(aggregates.data ?? [], (j) => (j.skills.length ? j.skills : null)).slice(0, 8);
            if (top.length === 0) {
              return (
                <p className="flex h-40 items-center justify-center gap-2 py-6 text-center text-[13px] text-text-muted">
                  <Activity size={14} aria-hidden="true" /> No skills yet — they appear once analysis
                  completes on your jobs.
                </p>
              );
            }
            const maxCount = top[0].count;
            return (
              <div className="animate-fade space-y-2.5 pt-1">
                {top.map((s) => (
                  <div key={s.name} className="flex items-center gap-3">
                    <Link
                      to={`/jobs?skill=${encodeURIComponent(s.name)}`}
                      className="w-32 shrink-0 truncate text-[13px] font-medium text-ink underline-offset-2 hover:text-brand-hover hover:underline"
                    >
                      {s.name}
                    </Link>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-alt">
                      <div className="h-full rounded-full bg-brand" style={{ width: `${(s.count / maxCount) * 100}%` }} />
                    </div>
                    <span className="w-10 text-right text-[12px] font-medium tabular-nums text-text-secondary">
                      {s.count}
                    </span>
                  </div>
                ))}
              </div>
            );
          })()}
        </ChartCard>

        <ChartCard
          title="Recent jobs"
          subtitle="Latest discoveries"
          actions={
            <Link to="/jobs" className="text-[12px] font-medium text-brand-hover underline-offset-2 hover:underline">
              View all jobs →
            </Link>
          }
        >
          <ul aria-live="polite">
            {aggregates.isPending ? (
              Array.from({ length: 5 }).map((_, i) => recentSkeletonRow(i))
            ) : aggregates.isError ? (
              <li className="py-6 text-center text-[13px] text-text-muted">Unable to load.</li>
            ) : (
              (aggregates.data ?? []).slice(0, 5).map((job) => (
                <li key={job.id} className="border-b border-hairline px-1 py-3 last:border-b-0">
                  <Link to={`/jobs/${job.id}`} className="flex items-center justify-between gap-4">
                    <div className="min-w-0">
                      <p className="truncate text-[13px] font-medium text-ink">{job.title ?? "Untitled role"}</p>
                      <p className="mt-0.5 truncate text-[11px] text-text-muted">
                        {job.company ?? "—"} · {job.location ?? "—"} · {relativeTime(job.discovered_at ?? job.posted_at) ?? "—"}
                      </p>
                    </div>
                    <StatusBadge status={job.analysis_status} size="sm" />
                  </Link>
                </li>
              ))
            )}
          </ul>
        </ChartCard>
      </div>
    </div>
  );
}
