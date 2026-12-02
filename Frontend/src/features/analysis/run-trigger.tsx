import { useState } from "react";
import { Play } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Input } from "../../components/ui/Input";
import { useToast } from "../../components/ui/Toast";
import { useStartAnalysisMutation } from "../../hooks/queries";
import type { DateFilter, DateFilterType } from "../../types/analysis";
import type { AnalysisRunStarted } from "../../types/analysis";

type FilterTab = DateFilterType;

const FILTER_OPTIONS: { value: FilterTab; label: string }[] = [
  { value: "today", label: "Today" },
  { value: "tomorrow", label: "Tomorrow" },
  { value: "last_7_days", label: "Last 7 Days" },
  { value: "custom", label: "Custom Range" },
  { value: "all_pending", label: "All Pending" },
];

function localDateISO(day: Date): string {
  const y = day.getFullYear();
  const m = String(day.getMonth() + 1).padStart(2, "0");
  const d = String(day.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/**
 * Run trigger (§8): date scope selection + non-blocking start.
 * The selected filter is sent to POST /analysis/run so the backend
 * applies the discovered_at window — never frontend-only filtering.
 */
export function RunTriggerCard({ pendingCount }: { pendingCount?: number }) {
  const toast = useToast();
  const run = useStartAnalysisMutation();
  const [filter, setFilter] = useState<FilterTab>("last_7_days");
  const [startDate, setStartDate] = useState(() =>
    localDateISO(new Date(Date.now() - 6 * 86_400_000)),
  );
  const [endDate, setEndDate] = useState(() => localDateISO(new Date()));

  const customValid =
    filter !== "custom" ||
    (/^\d{4}-\d{2}-\d{2}$/.test(startDate) &&
      /^\d{4}-\d{2}-\d{2}$/.test(endDate) &&
      startDate <= endDate);

  const hint =
    filter === "today"
      ? "Jobs discovered during the current calendar day."
      : filter === "tomorrow"
        ? "Jobs discovered during the next calendar day."
        : filter === "last_7_days"
          ? "Jobs discovered today and the previous six calendar days."
          : filter === "custom"
            ? "Jobs discovered within the inclusive date range."
            : "No date bound — the full pending backlog, newest first.";

  const onRun = () => {
    const body: DateFilter =
      filter === "all_pending"
        ? { type: "all_pending" }
        : filter === "custom"
          ? { type: "custom", start_date: startDate, end_date: endDate }
          : { type: filter };

    run.mutate(body, {
      onSuccess: (r: AnalysisRunStarted) =>
        toast(`Analysis run #${r.run_id} started`),
      onError: (e) => toast(e.message, "error"),
    });
  };

  return (
    <section
      className="rounded-lg border border-hairline bg-surface p-5"
      aria-labelledby="run-trigger-title"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="run-trigger-title" className="text-[14px] font-semibold text-ink">
            Trigger analysis
          </h2>
          <p className="mt-0.5 text-[12px] text-text-muted">{hint}</p>
        </div>
        <Button
          icon={<Play size={14} aria-hidden="true" />}
          loading={run.isPending}
          disabled={!customValid || run.isPending}
          onClick={onRun}
        >
          Run Analysis
        </Button>
      </div>

      <div className="mt-4">
        <SegmentedControl
          ariaLabel="Date scope"
          value={filter}
          onChange={(v) => setFilter(v as FilterTab)}
          options={FILTER_OPTIONS}
        />
      </div>

      {filter === "custom" ? (
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <div className="w-40">
            <label
              htmlFor="af-start"
              className="microcaps mb-1 block"
            >
              Start date
            </label>
            <Input
              id="af-start"
              type="date"
              value={startDate}
              invalid={!/^\d{4}-\d{2}-\d{2}$/.test(startDate)}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="w-40">
            <label
              htmlFor="af-end"
              className="microcaps mb-1 block"
            >
              End date
            </label>
            <Input
              id="af-end"
              type="date"
              value={endDate}
              invalid={!/^\d{4}-\d{2}-\d{2}$/.test(endDate)}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
        </div>
      ) : null}

      {filter === "all_pending" ? (
        <p className="mt-3 rounded-md bg-processing-soft px-3 py-2 text-[12px] leading-5 text-processing">
          Heads up: this queues every pending job
          {typeof pendingCount === "number" ? ` (${pendingCount} right now)` : ""}{" "}
          — not just a date window. For a small first pass pick Today or a Custom
          Range.
        </p>
      ) : null}
    </section>
  );
}
