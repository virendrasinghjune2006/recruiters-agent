import { useState } from "react";
import { Play, RotateCcw } from "lucide-react";
import { useWorkerRuns, useRunScrapeMutation } from "../../hooks/queries";
import { PageHeader } from "../../components/domain/PageHeader";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Skeleton } from "../../components/ui/Skeleton";
import { Button } from "../../components/ui/Button";
import { EmptyState, ErrorState } from "../../components/domain/States";
import { DataTable } from "../../components/domain/DataTable";
import type { Column } from "../../components/domain/DataTable";
import { useToast } from "../../components/ui/Toast";
import { durationBetween, formatTime, formatDate } from "../../lib/format/format";
import type { WorkerRun } from "../../types/worker";
import type { ApiError } from "../../lib/api/http";

function FunnelRow({ run }: { run: WorkerRun }) {
  return (
    <td colSpan={7} className="px-4 py-3">
      <div className="rounded-md bg-surface-alt px-3 py-2.5">
        <p className="microcaps mb-2">Email → job funnel</p>
        <p className="flex flex-wrap items-center gap-1.5 text-[13px] tabular-nums text-ink">
          <span className="rounded bg-surface px-2 py-0.5">{run.emails_found} found</span>
          <span aria-hidden="true">→</span>
          <span className="rounded bg-surface px-2 py-0.5">{run.emails_processed} processed</span>
          <span aria-hidden="true">→</span>
          <span className="rounded bg-surface px-2 py-0.5">{run.jobs_created} created</span>
          <span aria-hidden="true">·</span>
          <span className="rounded bg-surface px-2 py-0.5 text-text-secondary">{run.emails_skipped} skipped</span>
          {run.emails_failed > 0 ? (
            <>
              <span aria-hidden="true">·</span>
              <span className="rounded bg-failed-soft px-2 py-0.5 text-failed">{run.emails_failed} failed</span>
            </>
          ) : null}
        </p>
      </div>
    </td>
  );
}

/** Scraper Runs (§27). POST /worker/scrape is synchronous — minutes warning. */
export default function RunsPage() {
  const toast = useToast();
  const runs = useWorkerRuns(true);
  const scrape = useRunScrapeMutation();
  const [expanded, setExpanded] = useState<number | null>(null);

  const items = runs.data?.items ?? [];
  const last = items[0];

  const columns: Column<WorkerRun>[] = [
    { key: "id", header: "Run", cell: (r) => <span className="font-medium tabular-nums">#{r.id}</span> },
    { key: "status", header: "Status", cell: (r) => <StatusBadge status={r.status} size="sm" /> },
    { key: "started", header: "Started", cell: (r) => `${formatDate(r.started_at)} ${formatTime(r.started_at)}` },
    { key: "duration", header: "Duration", align: "right", cell: (r) => (r.status === "running" ? "live…" : durationBetween(r.started_at, r.finished_at)) },
    { key: "emails", header: "Emails", align: "right", hideBelowLg: true, cell: (r) => `${r.emails_processed}/${r.emails_found}` },
    { key: "jobs", header: "New jobs", align: "right", cell: (r) => r.jobs_created },
    {
      key: "expand",
      header: "",
      align: "right",
      cell: (r) => (
        <Button size="sm" variant="ghost" onClick={() => setExpanded(expanded === r.id ? null : r.id)} aria-expanded={expanded === r.id}>
          {expanded === r.id ? "Hide" : r.status === "failed" ? "Error detail" : "Details"}
        </Button>
      ),
    },
  ];

  return (
    <div className="animate-page">
      <PageHeader
        title="Scraper Runs"
        subtitle="Ingestion monitoring — email → job pipeline. Rows poll every 30s."
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="primary"
              icon={<Play size={15} aria-hidden="true" />}
              loading={scrape.isPending}
              onClick={() =>
                scrape.mutate(undefined, {
                  onSuccess: (summary) =>
                    toast(`Scrape finished — run #${summary.worker_run_id}: ${summary.jobs_created} new jobs`),
                  onError: (e) => toast(`Scrape failed: ${e.message}`, "error"),
                })
              }
            >
              Run scrape now
            </Button>
          </div>
        }
      />
      <p className="-mt-3 mb-4 flex items-center gap-1.5 text-[11px] text-text-muted">
        <RotateCcw size={11} aria-hidden="true" /> Synchronous — may take several minutes. This page
        keeps polling; a completed run appears in the table.
      </p>

      {scrape.isPending ? (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-processing-soft bg-processing-soft/50 px-4 py-2.5 text-[12px] text-processing">
          <span className="h-1.5 w-1.5 rounded-full bg-processing animate-dot-pulse" aria-hidden="true" />
          Scrape in progress — this can take several minutes. You can keep using the app.
        </div>
      ) : null}

      {/* Health band */}
      <div className="grid grid-cols-2 divide-x divide-y divide-hairline overflow-hidden rounded-lg border border-hairline bg-surface md:grid-cols-4 md:divide-y-0">
        <div className="px-5 py-4">
          <p className="microcaps">Recent runs</p>
          <p className="mt-1.5 text-[22px] font-semibold tabular-nums">{runs.isPending ? "—" : items.length}</p>
        </div>
        <div className="px-5 py-4">
          <p className="microcaps">Last run</p>
          <div className="mt-1.5 flex items-center gap-2">
            {runs.isPending ? (
              <Skeleton className="h-5 w-24" />
            ) : last ? (
              <>
                <StatusBadge status={last.status} size="sm" />
                <span className="text-[13px] text-text-secondary">#{last.id}</span>
              </>
            ) : (
              <span className="text-[13px] text-text-muted">—</span>
            )}
          </div>
        </div>
        <div className="px-5 py-4">
          <p className="microcaps">Jobs created (last)</p>
          <p className="mt-1.5 text-[22px] font-semibold tabular-nums">{runs.isPending ? "—" : last?.jobs_created ?? 0}</p>
        </div>
        <div className="px-5 py-4">
          <p className="microcaps">Errors (last)</p>
          <p className={`mt-1.5 text-[22px] font-semibold tabular-nums ${(last?.error_message || last?.emails_failed) ? "text-failed" : ""}`}>
            {runs.isPending ? "—" : last?.error_message ? "1" : (last?.emails_failed ?? 0)}
          </p>
        </div>
      </div>

      {runs.isError && !runs.data ? (
        <div className="mt-4">
          <ErrorState
            title="Can't reach the worker history"
            message={(runs.error as ApiError).message}
            onRetry={() => void runs.refetch()}
            retrying={runs.isRefetching}
          />
        </div>
      ) : runs.isPending ? (
        <div className="mt-4 space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full rounded-lg" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            title="No scraper runs yet"
            description="The first run happens when you trigger POST /worker/scrape — the worker ingests postings received over email."
            action={
              <Button
                variant="primary"
                icon={<Play size={15} aria-hidden="true" />}
                onClick={() =>
                  scrape.mutate(undefined, {
                    onSuccess: (summary) => toast(`Scrape finished — ${summary.jobs_created} new jobs`),
                    onError: (e) => toast(e.message, "error"),
                  })
                }
              >
                Run scrape now
              </Button>
            }
          />
          <p className="mt-2 text-center text-[11px] text-text-muted">First run can take several minutes.</p>
        </div>
      ) : (
        <div className="mt-4">
          <DataTable columns={columns} rows={items} />
          {expanded !== null
            ? (() => {
                const run = items.find((r) => r.id === expanded);
                if (!run) return null;
                if (run.status === "failed") {
                  const interruptedOnRestart = run.error_message?.startsWith(
                    "Schema migration interrupted previous run; run marked failed on restart",
                  );
                  return (
                    <div className="mt-2 rounded-lg border border-hairline bg-failed-soft/60 p-4 text-[12px] leading-5">
                      <p className="font-medium text-failed">error_message · run #{run.id}</p>
                      <p className="mt-1 text-ink">{run.error_message ?? "No error detail provided"}</p>
                      <p className="mt-1.5 text-text-secondary">
                        {interruptedOnRestart
                          ? "The backend restarted while this run was active. This entry is historical; a new scrape creates a separate run."
                          : "Review the error above, then trigger a new scrape if appropriate. Failed runs remain in history."}
                      </p>
                    </div>
                  );
                }
                return (
                  <table className="mt-2 w-full border-collapse">
                    <tbody>
                      <tr>
                        <FunnelRow run={run} />
                      </tr>
                    </tbody>
                  </table>
                );
              })()
            : null}
        </div>
      )}
    </div>
  );
}
