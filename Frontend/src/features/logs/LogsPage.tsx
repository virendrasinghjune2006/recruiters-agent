import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, ScrollText, Search } from "lucide-react";
import {
  useAnalysisLogs,
  useAnalysisRuns,
} from "../../hooks/queries";
import { PageHeader } from "../../components/domain/PageHeader";
import { ErrorState } from "../../components/domain/States";
import { EmptyState } from "../../components/domain/States";
import { RefreshButton, LiveChip } from "../../components/domain/RefreshButton";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Input } from "../../components/ui/Input";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";
import type { LogEntry, LogFilters, LogKind } from "../../types/analysis";
import { relativeTime } from "../../lib/format/format";
import { POLL_INTERVAL_MS } from "../../config/api";

type KindTab = "all" | LogKind;

const LEVEL_OPTIONS = [
  { value: "", label: "All levels" },
  { value: "INFO", label: "INFO" },
  { value: "WARNING", label: "WARNING" },
  { value: "ERROR", label: "ERROR" },
  { value: "CRITICAL", label: "CRITICAL" },
];

/** Token-class severity chip — semantic colors only (rule 6). */
function LevelChip({ level }: { level: LogEntry["level"] }) {
  const cls =
    level === "CRITICAL"
      ? "bg-failed-soft text-failed ring-1 ring-failed"
      : level === "ERROR"
        ? "bg-failed-soft text-failed"
        : level === "WARNING"
          ? "bg-processing-soft text-processing"
          : "bg-surface-alt text-text-secondary";
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-semibold tracking-wide ${cls}`}
    >
      {level}
    </span>
  );
}

function LogRow({
  entry,
  expanded,
  onToggle,
}: {
  entry: LogEntry;
  expanded: boolean;
  onToggle: () => void;
}) {
  const expandable = entry.detail !== null || entry.kind === "error";
  const isError = entry.kind === "error";

  return (
    <>
      <tr
        className={`border-b border-hairline transition-colors hover:bg-surface-alt/60 ${
          isError ? "bg-failed-soft/40" : ""
        }`}
      >
        <td className="px-3 py-2.5 align-top">
          <button
            type="button"
            onClick={expandable ? onToggle : undefined}
            disabled={!expandable}
            aria-expanded={expandable ? expanded : undefined}
            className="inline-flex items-center gap-1 text-[12px] text-text-secondary disabled:cursor-default"
            title={expandable ? "Toggle technical detail" : undefined}
          >
            {expandable ? (
              expanded ? (
                <ChevronDown size={13} aria-hidden="true" />
              ) : (
                <ChevronRight size={13} aria-hidden="true" />
              )
            ) : (
              <span className="inline-block w-[13px]" />
            )}
            <span className="tabular-nums">{relativeTime(entry.created_at) ?? "—"}</span>
          </button>
        </td>
        <td className="px-3 py-2.5 align-top">
          <LevelChip level={entry.level} />
        </td>
        <td className="px-3 py-2.5 align-top text-[12px] font-medium text-ink">
          {entry.component}
        </td>
        <td className="px-3 py-2.5 align-top text-[12px] leading-5 text-ink">
          {entry.message}
        </td>
        <td className="px-3 py-2.5 align-top text-right tabular-nums text-text-secondary text-[12px]">
          {entry.run_id !== null ? `#${entry.run_id}` : "—"}
        </td>
      </tr>
      {expanded && expandable ? (
        <tr className={`border-b border-hairline ${isError ? "bg-failed-soft/40" : ""}`}>
          <td colSpan={5} className="px-3 pb-3">
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-md border border-hairline bg-canvas/70 px-3 py-2.5 text-[11px] leading-5 text-text-secondary">
              {entry.detail ?? "No technical detail recorded for this event."}
            </pre>
          </td>
        </tr>
      ) : null}
    </>
  );
}

function LogTableSkeleton({ rows = 8 }: { rows?: number }) {
  return (
    <>
      {Array.from({ length: rows }).map((_, i) => (
        <tr key={i} className="border-b border-hairline last:border-b-0">
          <td className="px-3 py-3"><Skeleton className="h-3.5 w-16" /></td>
          <td className="px-3 py-3"><Skeleton className="h-4 w-14 rounded-full" /></td>
          <td className="px-3 py-3"><Skeleton className="h-3.5 w-20" /></td>
          <td className="px-3 py-3"><Skeleton className="h-3.5 w-72" /></td>
          <td className="px-3 py-3"><Skeleton className="ml-auto h-3.5 w-8" /></td>
        </tr>
      ))}
    </>
  );
}

function LogsTable({
  entries,
  loading,
  emptyTitle,
  emptyDescription,
}: {
  entries: LogEntry[];
  loading?: boolean;
  emptyTitle: string;
  emptyDescription: string;
}) {
  const showSkeleton = Boolean(loading) && entries.length === 0;

  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-surface">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-left">
          <thead>
            <tr className="border-b border-hairline bg-canvas/60">
              <th scope="col" className="microcaps px-3 py-2.5">Time</th>
              <th scope="col" className="microcaps px-3 py-2.5">Level</th>
              <th scope="col" className="microcaps px-3 py-2.5">Component</th>
              <th scope="col" className="microcaps px-3 py-2.5">Message</th>
              <th scope="col" className="microcaps px-3 py-2.5 text-right">Run</th>
            </tr>
          </thead>
          <tbody>
            {showSkeleton ? (
              <LogTableSkeleton rows={6} />
            ) : entries.length === 0 ? (
              <tr>
                <td colSpan={5}>
                  <EmptyState
                    title={emptyTitle}
                    description={emptyDescription}
                    icon={<ScrollText size={20} aria-hidden="true" />}
                  />
                </td>
              </tr>
            ) : (
              entries.map((entry, idx) => (
                <LogRowContainer key={entry.id ?? idx} entry={entry} />
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** Keeps per-row expansion state local (keys are stable ids). */
function LogRowContainer({ entry }: { entry: LogEntry }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <LogRow
      entry={entry}
      expanded={expanded}
      onToggle={() => setExpanded((e) => !e)}
    />
  );
}

/**
 * Logs / Operations screen (§20–21). Two clearly separated categories:
 *
 *   Application Logs          kind="app"   (INFO/WARNING run + batch activity)
 *   Backend / Terminal Errors kind="error" (ERROR/CRITICAL + technical detail)
 *
 * All data comes from GET /analysis/logs (PostgreSQL log_entries) —
 * filters map to backend query params; nothing is filtered client-side.
 */
export default function LogsPage() {
  const [kindTab, setKindTab] = useState<KindTab>("all");
  const [level, setLevel] = useState("");
  const [component, setComponent] = useState("");
  const [runIdText, setRunIdText] = useState("");
  const [search, setSearch] = useState("");
  const [since, setSince] = useState("");

  const runId = Number.parseInt(runIdText, 10);

  const filters = useMemo<LogFilters>(
    () => ({
      ...(kindTab === "all" ? {} : { kind: kindTab }),
      ...(level ? { level } : {}),
      ...(component ? { component } : {}),
      ...(Number.isFinite(runId) ? { run_id: runId } : {}),
      ...(search.trim() ? { q: search.trim() } : {}),
      ...(since ? { since } : {}),
      limit: 200,
    }),
    [kindTab, level, component, runId, runIdText, search, since],
  );

  const logs = useAnalysisLogs(filters, POLL_INTERVAL_MS);
  const runs = useAnalysisRuns(20, false);

  const entries = logs.data?.items ?? [];
  const total = logs.data?.total ?? 0;

  // Actual components seen in the data (never a hardcoded platform list).
  const componentOptions = useMemo(() => {
    const seen = new Map<string, number>();
    for (const entry of entries) {
      seen.set(entry.component, (seen.get(entry.component) ?? 0) + 1);
    }
    // Merge in components from recent run history is unnecessary — the
    // row list itself is the source once any logs exist.
    return Array.from(seen.keys()).sort();
  }, [entries]);

  const onRefresh = () => void logs.refetch();

  const clearFilters = () => {
    setKindTab("all");
    setLevel("");
    setComponent("");
    setRunIdText("");
    setSearch("");
    setSince("");
  };

  return (
    <div className="animate-page">
      <PageHeader
        title="Logs & Operations"
        subtitle="Application activity and backend/terminal failures, persisted from the analyzer, scraper and API — polled every 30s."
        actions={
          <>
            <LiveChip label="Polled every 30s" />
            <RefreshButton refreshing={logs.isRefetching} onClick={onRefresh} />
          </>
        }
      />

      {/* Filters (§21) — every control maps to a GET /analysis/logs param */}
      <section
        className="rounded-lg border border-hairline bg-surface p-4"
        aria-label="Log filters"
      >
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <p className="microcaps mb-1.5">Category</p>
            <SegmentedControl
              size="sm"
              ariaLabel="Log category"
              value={kindTab}
              onChange={(v) => setKindTab(v as KindTab)}
              options={[
                { value: "all", label: "All" },
                { value: "app", label: "Application" },
                { value: "error", label: "Backend errors" },
              ]}
            />
          </div>

          <div className="w-36">
            <label htmlFor="log-level" className="microcaps mb-1 block">Level</label>
            <Input
              id="log-level"
              list="log-level-options"
              value={level}
              placeholder="All levels"
              onChange={(e) => setLevel(e.target.value)}
            />
            <datalist id="log-level-options">
              {LEVEL_OPTIONS.map((o) => (
                <option key={o.value} value={o.value} />
              ))}
            </datalist>
          </div>

          <div className="w-40">
            <label htmlFor="log-component" className="microcaps mb-1 block">Component</label>
            <Input
              id="log-component"
              list="log-component-options"
              value={component}
              placeholder="Any component"
              onChange={(e) => setComponent(e.target.value)}
            />
            <datalist id="log-component-options">
              {componentOptions.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </div>

          <div className="w-28">
            <label htmlFor="log-run" className="microcaps mb-1 block">Run ID</label>
            <Input
              id="log-run"
              value={runIdText}
              inputMode="numeric"
              placeholder="Any"
              onChange={(e) => setRunIdText(e.target.value.replace(/\D/g, ""))}
            />
          </div>

          <div className="w-40">
            <label htmlFor="log-since" className="microcaps mb-1 block">Since date</label>
            <Input
              id="log-since"
              type="date"
              value={since}
              onChange={(e) => setSince(e.target.value)}
            />
          </div>

          <div className="min-w-52 flex-1">
            <label htmlFor="log-search" className="microcaps mb-1 block">Search</label>
            <Input
              id="log-search"
              value={search}
              placeholder="Search message or detail…"
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <Button variant="ghost" onClick={clearFilters} icon={<Search size={14} aria-hidden="true" />}>
            Clear filters
          </Button>
        </div>
        <p className="mt-2.5 text-[11px] text-text-muted">
          {logs.data ? `${total} matching log event${total === 1 ? "" : "s"} (showing ${entries.length})` : "Loading…"}
          {runs.data?.items.length ? ` · analyzer runs available: ${runs.data.items.length}` : ""}
        </p>
      </section>

      {logs.isError && !logs.data ? (
        <div className="mt-4">
          <ErrorState
            message={(logs.error as Error).message}
            onRetry={() => void logs.refetch()}
            retrying={logs.isRefetching}
          />
        </div>
      ) : (
        <>
          {/* Category 1 — Application logs (kind=app) */}
          <div className="mt-4 grid items-start gap-4 xl:grid-cols-2">
            <section aria-labelledby="app-logs-title">
              <h2
                id="app-logs-title"
                className="mb-2 flex items-center gap-2 text-[13px] font-semibold text-ink"
              >
                Application logs
                <span className="rounded-full bg-pending-soft px-2 py-0.5 text-[10px] font-medium text-text-secondary">
                  kind: app · INFO / WARNING
                </span>
              </h2>
              <LogsTable
                entries={entries.filter((e) => e.kind === "app")}
                loading={logs.isPending}
                emptyTitle="No application logs"
                emptyDescription="Run the analyzer or scraper — run lifecycle and batch events appear here."
              />
            </section>

            {/* Category 2 — Backend / terminal errors (kind=error) */}
            <section aria-labelledby="error-logs-title">
              <h2
                id="error-logs-title"
                className="mb-2 flex items-center gap-2 text-[13px] font-semibold text-ink"
              >
                Backend / terminal errors
                <span className="rounded-full bg-failed-soft px-2 py-0.5 text-[10px] font-medium text-failed">
                  kind: error · ERROR / CRITICAL
                </span>
              </h2>
              <LogsTable
                entries={entries.filter((e) => e.kind === "error")}
                loading={logs.isPending}
                emptyTitle="No backend errors"
                emptyDescription="Groq API failures, database exceptions and worker crashes land here with technical detail."
              />
            </section>
          </div>

          <p className="mt-3 text-[11px] text-text-muted">
            Note: the two categories are separated by the log `kind` field
            persisted in PostgreSQL — rows are never mixed. Expand a row for
            its technical detail (tracebacks for backend errors).
          </p>
        </>
      )}
    </div>
  );
}
