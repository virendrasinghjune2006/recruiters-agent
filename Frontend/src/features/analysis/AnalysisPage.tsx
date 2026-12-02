import { useState } from "react";
import { Link } from "react-router-dom";
import { RotateCcw, ChevronDown, ChevronUp, ExternalLink } from "lucide-react";
import {
  useAnalysisStats,
  useAnalysisDashboard,
  useAnalysisRuns,
  useJobs,
  useJobAnalysis,
  useResetAnalysisMutation,
} from "../../hooks/queries";
import { PageHeader } from "../../components/domain/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Skeleton, Spinner } from "../../components/ui/Skeleton";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Button } from "../../components/ui/Button";
import { EmptyState, ErrorState } from "../../components/domain/States";
import { RefreshButton, LiveChip } from "../../components/domain/RefreshButton";
import { Pagination } from "../../components/domain/Pagination";
import { useToast } from "../../components/ui/Toast";
import { relativeTime } from "../../lib/format/format";
import { POLL_INTERVAL_MS } from "../../config/api";
import type { ApiError } from "../../lib/api/http";
import type { Job } from "../../types/job";

import { RunTriggerCard } from "./run-trigger";
import { RunProgressCard } from "./run-progress";
import {
  RunMetricCards,
  JobMetricCards,
  BreakdownBars,
} from "./dashboard-cards";
import { TrendChart } from "./trend-chart";
import { JdAvailabilityCard, RunHistoryCard } from "./run-history";

type QueueTab = "all" | "pending" | "processing" | "completed" | "failed";
const QUEUE_PAGE_SIZE = 12;

function QueueRow({ job, onInspect }: { job: Job; onInspect: (job: Job) => void }) {
  const toast = useToast();
  const reset = useResetAnalysisMutation(job.id);
  const [expand, setExpand] = useState(false);
  const failed = job.analysis_status === "failed";
  const processing = job.analysis_status === "processing";

  return (
    <>
      <tr className="border-b border-hairline transition-colors hover:bg-surface-alt/60">
        <td className="px-4 py-3">
          <button
            type="button"
            onClick={() => onInspect(job)}
            className="text-left text-[13px] font-medium text-ink underline-offset-2 hover:text-brand-hover hover:underline"
          >
            {job.title ?? "Untitled role"}
          </button>
          <p className="mt-0.5 text-[11px] text-text-muted">{job.company ?? "—"}</p>
        </td>
        <td className="px-4 py-3">
          <StatusBadge status={job.analysis_status} size="sm" />
        </td>
        <td className="px-4 py-3 text-[13px] tabular-nums text-text-secondary">{job.analysis_version ?? "—"}</td>
        <td className="hidden px-4 py-3 text-[13px] text-text-secondary lg:table-cell">
          {relativeTime(job.discovered_at ?? job.posted_at) ?? "—"}
        </td>
        <td className="px-4 py-3 text-right">
          {processing ? (
            <span className="flex justify-end items-center gap-1.5" title="Analyzer working">
              <Spinner size={14} />
              <span className="sr-only">Analyzer working</span>
            </span>
          ) : failed ? (
            <div className="flex justify-end gap-1.5">
              <Button
                size="sm"
                variant="secondary"
                icon={<RotateCcw size={13} aria-hidden="true" />}
                loading={reset.isPending}
                onClick={() =>
                  reset.mutate(undefined, {
                    onSuccess: () => toast("Analysis reset — queued as pending"),
                    onError: (e) => toast(e.message, "error"),
                  })
                }
              >
                Retry
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setExpand(e => !e)} aria-expanded={expand}>
                {expand ? <ChevronUp size={14} aria-hidden="true" /> : <ChevronDown size={14} aria-hidden="true" />}
                <span className="sr-only">Toggle error detail</span>
              </Button>
            </div>
          ) : (
            <Button size="sm" variant="ghost" onClick={() => onInspect(job)}>
              Inspect →
            </Button>
          )}
        </td>
      </tr>
      {failed && expand ? (
        <tr className="border-b border-hairline">
          <td colSpan={5} className="px-4 py-3">
            <div className="rounded-md bg-failed-soft px-3 py-2.5">
              <p className="text-[12px] font-medium text-failed">analysis_error</p>
              <p className="mt-1 text-[12px] leading-5 text-ink">{job.analysis_error ?? "No error detail provided"}</p>
              <div className="mt-2 flex gap-3">
                <Link
                  to={`/jobs/${job.id}`}
                  className="inline-flex items-center gap-1 text-[12px] font-medium text-brand-hover underline-offset-2 hover:underline"
                >
                  View job <ExternalLink size={12} aria-hidden="true" />
                </Link>
                <Button size="sm" variant="ghost" icon={<RotateCcw size={13} aria-hidden="true" />} loading={reset.isPending} onClick={() => reset.mutate(undefined, {
                  onSuccess: () => toast("Analysis reset — queued as pending"),
                  onError: (e) => toast(e.message, "error"),
                })}>
                  Retry analysis
                </Button>
              </div>
            </div>
          </td>
        </tr>
      ) : null}
    </>
  );
}

function RowSkeletons({ rows = 6 }: { rows?: number }) {
  return (
    <>
      {Array.from({ length: rows }).map((_, i) => (
        <tr key={i} className="border-b border-hairline last:border-b-0">
          <td className="px-4 py-3.5"><Skeleton className="h-3.5 w-48" /></td>
          <td className="px-4 py-3.5"><Skeleton className="h-5 w-20 rounded-full" /></td>
          <td className="px-4 py-3.5"><Skeleton className="h-3.5 w-8" /></td>
          <td className="hidden px-4 py-3.5 lg:table-cell"><Skeleton className="h-3.5 w-14" /></td>
          <td className="px-4 py-3.5"><Skeleton className="ml-auto h-5 w-16 rounded-full" /></td>
        </tr>
      ))}
    </>
  );
}

function InspectPanel({ job }: { job: Job }) {
  const analysis = useJobAnalysis(job.id, false);
  return (
    <section className="rounded-lg border border-hairline bg-surface p-4">
      <p className="microcaps mb-2">Inspect</p>
      <Link
        to={`/jobs/${job.id}`}
        className="text-[13px] font-semibold text-ink underline-offset-2 hover:text-brand-hover hover:underline"
      >
        {job.title ?? "Untitled role"}
      </Link>
      <p className="mt-0.5 text-[11px] text-text-muted">{job.company ?? "—"} · {job.source ?? "—"}</p>
      <div className="mt-2 grid grid-cols-2 gap-x-4 text-[12px] text-text-secondary">
        <span>Status</span><span className="text-right font-medium text-ink">{job.analysis_status}</span>
        <span>Version</span><span className="text-right font-medium text-ink tabular-nums">{job.analysis_version ?? "—"}</span>
        <span>Attempts</span>
        <span className="text-right font-medium text-ink tabular-nums">
          {analysis.data?.analysis_attempts ?? "—"}
        </span>
        <span>Analyzed</span>
        <span className="text-right font-medium text-ink">{relativeTime(analysis.data?.analyzed_at ?? null) ?? "—"}</span>
        {analysis.isError ? (
          <span className="col-span-2 mt-1 rounded bg-failed-soft px-2 py-1 text-[11px] text-failed">
            Analysis endpoint error: {(analysis.error as ApiError).message}
          </span>
        ) : null}
      </div>
    </section>
  );
}

function KpiSkeletons({ cards = 4 }: { cards?: number }) {
  return (
    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
      {Array.from({ length: cards }).map((_, i) => (
        <div key={i} className="rounded-lg border border-hairline bg-surface p-5">
          <Skeleton className="h-3 w-24" />
          <Skeleton className="mt-3 h-8 w-16" />
          <Skeleton className="mt-2 h-3 w-32" />
        </div>
      ))}
    </div>
  );
}

/**
 * JD Intelligence Analyzer screen (§7) — trigger + live progress +
 * dashboard (§12–§19) + the analysis queue. Polled every 30s; while a
 * run is active the run/dashboard data polls every 3s for progress.
 */
export default function AnalysisPage() {
  const stats = useAnalysisStats(true);
  const runs = useAnalysisRuns(20);
  const [tab, setTab] = useState<QueueTab>("all");
  const [page, setPage] = useState(1);
  const [inspected, setInspected] = useState<Job | null>(null);

  const activeRun =
    runs.data?.items.find((run) => run.status === "running") ?? null;
  const latestRun = runs.data?.items[0] ?? null;

  // Single dashboard query; re-polls faster while a run executes (§18).
  const dashboard = useAnalysisDashboard(activeRun ? 3000 : POLL_INTERVAL_MS);

  const queue = useJobs(
    {
      page,
      page_size: QUEUE_PAGE_SIZE,
      ...(tab === "all" ? {} : { analysis_status: tab }),
    },
    true,
  );

  const queueData = queue.data;
  const d = dashboard.data;
  const total =
    (stats.data?.pending ?? 0) +
    (stats.data?.processing ?? 0) +
    (stats.data?.completed ?? 0) +
    (stats.data?.failed ?? 0) +
    (stats.data?.no_jd ?? 0);

  const onRefresh = () => {
    void stats.refetch();
    void queue.refetch();
    void dashboard.refetch();
    void runs.refetch();
  };

  return (
    <div className="animate-page">
      <PageHeader
        title="JD Intelligence Analyzer"
        subtitle="Independent agent: reads stored JDs from PostgreSQL, analyzes them with Groq, and persists validated structure — polled every 30s."
        actions={
          <>
            <LiveChip label="Polled every 30s" />
            <RefreshButton
              refreshing={stats.isFetching || queue.isFetching || dashboard.isFetching || runs.isFetching}
              onClick={onRefresh}
            />
          </>
        }
      />

      {dashboard.isError && !d ? (
        <ErrorState
          message={(dashboard.error as ApiError).message}
          onRetry={() => void dashboard.refetch()}
          retrying={dashboard.isRefetching}
        />
      ) : (
        <>
          <RunTriggerCard pendingCount={d?.jobs.pending} />
          <div className="mt-4">
            <RunProgressCard run={activeRun ?? latestRun} />
          </div>
        </>
      )}

      <div className="mt-4">
        {d ? (
          <RunMetricCards data={d} />
        ) : dashboard.isPending ? (
          <KpiSkeletons />
        ) : null}
      </div>

      <div className="mt-4">
        {d ? <JobMetricCards data={d} /> : null}
      </div>

      {d ? (
        <>
          <div className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <TrendChart points={d.timeline} />
            <BreakdownBars
              title="Category distribution"
              subtitle="Analyzed jobs by selected category"
              rows={d.categories.map((c) => ({ label: c.category, count: c.count }))}
              emptyText="No analyzed jobs yet — categories appear after the first successful run."
            />
          </div>

          <div className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
            <BreakdownBars
              title="Jobs by platform"
              subtitle="Actual source values in the database"
              rows={d.platforms.map((p) => ({ label: p.source, count: p.count }))}
              emptyText="No jobs stored yet."
            />
            <JdAvailabilityCard data={d.jd_availability} />
          </div>
        </>
      ) : null}

      {d ? (
        <div className="mt-4">
          <RunHistoryCard
            runs={(runs.data?.items ?? []).slice(0, 10)}
          />
        </div>
      ) : null}

      {/* Analysis lifecycle band */}
      <div className="mt-4 overflow-hidden rounded-lg border border-hairline bg-surface">
        <div className="grid grid-cols-2 divide-x divide-y divide-hairline md:grid-cols-5 md:divide-y-0">
          {(
            [
              ["pending", stats.data?.pending],
              ["processing", stats.data?.processing],
              ["completed", stats.data?.completed],
              ["failed", stats.data?.failed],
              ["no_jd", stats.data?.no_jd],
            ] as const
          ).map(
            ([status, count]) => (
              <div key={status} className="px-5 py-4">
                <StatusBadge status={status} size="sm" />
                <p className={`mt-2 text-[24px] font-semibold tabular-nums ${status === "failed" ? "text-failed" : status === "completed" ? "text-success" : status === "processing" ? "text-processing" : "text-ink"}`}>
                  {stats.isPending ? "—" : (count ?? "—")}
                </p>
                <p className="mt-0.5 text-[11px] text-text-muted">
                  {status === "processing" ? "being analyzed right now" : status === "failed" ? "error — retry available" : status === "completed" ? "intelligence ready" : status === "no_jd" ? "no stored JD — skipped" : "waiting for the analyzer"}
                </p>
              </div>
            ),
          )}
        </div>
        <div className="flex flex-wrap items-center gap-4 border-t border-hairline px-5 py-2.5 text-[11px] text-text-muted">
          <span className="tabular-nums">analysis_version {stats.data?.analysis_version ?? "—"}</span>
          <span className="tabular-nums">analysis_retries_configured {stats.data?.analysis_retries_configured ?? "—"}</span>
          <span className="tabular-nums">queue {total} jobs · {queueData?.total ?? "—"} shown</span>
          <span className="ml-auto">Note: calling these stats endpoints never mutates analysis state</span>
        </div>
      </div>

      <div className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
        {/* Queue */}
        <div className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <SegmentedControl
              size="sm"
              ariaLabel="Queue filter"
              value={tab}
              onChange={(v) => {
                setTab(v as QueueTab);
                setPage(1);
              }}
              options={[
                { value: "all", label: `All${stats.data ? ` (${total})` : ""}` },
                { value: "pending", label: `Pending${stats.data ? ` (${stats.data.pending})` : ""}` },
                { value: "processing", label: `Processing${stats.data ? ` (${stats.data.processing})` : ""}` },
                { value: "completed", label: `Completed${stats.data ? ` (${stats.data.completed})` : ""}` },
                { value: "failed", label: `Failed${stats.data ? ` (${stats.data.failed})` : ""}` },
              ]}
            />
          </div>

          {queue.isError && !queueData ? (
            <ErrorState
              message={(queue.error as ApiError).message}
              onRetry={() => void queue.refetch()}
              retrying={queue.isRefetching}
            />
          ) : queueData && queueData.items.length === 0 && queue.isSuccess ? (
            <EmptyState
              title={
                tab === "all" ? "No pending analysis" : `No ${tab} jobs`
              }
              description={
                tab === "all"
                  ? "Every job has been processed. New discoveries are queued as pending automatically."
                  : `Jobs in “${tab}” will appear here as the pipeline churns.`
              }
              action={
                <Link to="/jobs" className="inline-flex h-9 items-center rounded-md border border-hairline bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-canvas">
                  Open Jobs
                </Link>
              }
            />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-hairline bg-surface">
              <table className="w-full min-w-[520px] border-collapse text-left">
                <thead>
                  <tr className="border-b border-hairline bg-canvas/60">
                    <th scope="col" className="microcaps px-4 py-2.5">Job</th>
                    <th scope="col" className="microcaps px-4 py-2.5">Status</th>
                    <th scope="col" className="microcaps px-4 py-2.5">Version</th>
                    <th scope="col" className="microcaps hidden px-4 py-2.5 lg:table-cell">Discovered</th>
                    <th scope="col" className="microcaps px-4 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {queue.isPending ? <RowSkeletons rows={8} /> : (queueData?.items ?? []).map((job) => (
                    <QueueRow key={job.id} job={job} onInspect={(j) => setInspected(j)} />
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {queueData && queueData.pages > 1 ? (
            <div className="mt-3">
              <Pagination data={{ page: queueData.page, pages: queueData.pages, total: queueData.total, page_size: queueData.page_size }} onPage={setPage} />
            </div>
          ) : null}
        </div>

        {/* Right panel */}
        <div className="space-y-4">
          {inspected ? <InspectPanel job={inspected} /> : null}

          <section className="rounded-lg border border-hairline bg-surface p-4">
            <p className="microcaps mb-2">Live activity</p>
            <p className="text-[12px] leading-5 text-text-secondary">
              Watch the queue above — rows shift from <span className="text-pending-soft">pending</span> to{" "}
              <StatusBadge status="processing" size="sm" /> as the analyzer runs, then land on{" "}
              <StatusBadge status="completed" size="sm" /> or <StatusBadge status="failed" size="sm" />.
            </p>
          </section>

          <section className="rounded-lg border border-hairline bg-surface p-4">
            <p className="microcaps mb-2">Known behaviors</p>
            <ul className="list-disc space-y-1.5 pl-4 text-[12px] leading-5 text-text-secondary">
              <li>Analysis runs only on jobs with a captured description (has_description gate).</li>
              <li>Discovered jobs always start as <code>pending</code>; jobs without a JD become <code>no_jd</code> and skip Groq entirely.</li>
              <li>Run Analysis triggers a background run — use the date scope to bound it (Today, Last 7 Days, Custom Range…).</li>
              <li>Reset moves a job back to <code>pending</code> — a later run re-picks it, retries honor the configured limit.</li>
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}
