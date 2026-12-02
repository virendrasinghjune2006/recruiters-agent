import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ChevronLeft, ChevronRight, SlidersHorizontal } from "lucide-react";
import { useJobs } from "../../hooks/queries";
import { useViewport } from "../../hooks/use-media-query";
import { PageHeader } from "../../components/domain/PageHeader";
import { JobCard } from "../../components/domain/JobCard";
import { JobCardSkeleton } from "../../components/domain/JobCard";
import { EmptyState, ErrorState } from "../../components/domain/States";
import { ActiveFilterChips, TriStateSegments, FilterSection, SearchInput } from "../../components/domain/FilterPanel";
import type { TriState } from "../../components/domain/FilterPanel";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Select } from "../../components/ui/Input";
import { Button } from "../../components/ui/Button";
import { Drawer } from "../../components/ui/Drawer";
import { Input } from "../../components/ui/Input";
import { RefreshButton } from "../../components/domain/RefreshButton";
import { useToast } from "../../components/ui/Toast";
import {
  CATEGORIES,
  SENIORITIES,
  EMPLOYMENT_TYPES,
  WORK_MODES,
  ANALYSIS_STATUSES,
} from "../../types/job";
import { JobPreviewPane } from "./JobPreviewPane";
import { useJobFilters } from "./use-job-filters";
import type { ApiError } from "../../lib/api/http";

export const JOBS_PAGE_SIZE = 10;

const enumOptions = (values: readonly string[]) => [
  { value: "", label: `Any` },
  ...values.map((v) => ({ value: v, label: v })),
];

/**
 * Job Explorer — the golden page. Desktop/tablet: master-detail split.
 * Mobile: list; selecting a card routes to the full-screen detail page.
 */
export default function JobsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const viewport = useViewport();
  const filtersCtl = useJobFilters();
  const {
    filters,
    apiFilters,
    page,
    setPage,
    setParam,
    setBoolean,
    getBoolean,
    clearAll,
    activeCount,
    jd,
    setJd,
    notInterested,
    setNotInterested,
    appliedBy,
    setAppliedBy,
    activity,
    setActivity,
  } = filtersCtl;

  const [searchDraft, setSearchDraft] = useState(filters.search ?? "");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  // Debounce search → URL param.
  useEffect(() => {
    const t = window.setTimeout(() => {
      if ((filters.search ?? "") !== searchDraft) {
        setParam("search", searchDraft || undefined);
      }
    }, 350);
    return () => window.clearTimeout(t);
  }, [searchDraft, filters.search, setParam]);

  // Keep the draft in sync when the URL changes externally (palette, chips).
  useEffect(() => {
    setSearchDraft(filters.search ?? "");
  }, [filters.search]);

  const jobsQuery = useJobs({ ...apiFilters, page, page_size: JOBS_PAGE_SIZE });

  const items = useMemo(() => jobsQuery.data?.items ?? [], [jobsQuery.data]);
  const data = jobsQuery.data;

  // Auto-select the first job on desktop/tablet when nothing is selected.
  useEffect(() => {
    if (viewport === "mobile") return;
    if (!jobsQuery.isSuccess) return;
    if (selectedId !== null && items.some((j) => j.id === selectedId)) return;
    setSelectedId(items[0]?.id ?? null);
  }, [jobsQuery.isSuccess, items, selectedId, viewport]);

  const chips = useMemo(() => {
    const out: { key: string; label: string; onRemove: () => void }[] = [];
    if (filters.search) out.push({ key: "search", label: `“${filters.search}”`, onRemove: () => setSearchDraft("") });
    if (filters.category) out.push({ key: "category", label: filters.category, onRemove: () => setParam("category", undefined) });
    if (filters.work_mode) out.push({ key: "work_mode", label: filters.work_mode, onRemove: () => setParam("work_mode", undefined) });
    if (filters.seniority) out.push({ key: "seniority", label: filters.seniority, onRemove: () => setParam("seniority", undefined) });
    if (filters.employment_type) out.push({ key: "employment_type", label: filters.employment_type, onRemove: () => setParam("employment_type", undefined) });
    if (filters.analysis_status) out.push({ key: "analysis_status", label: `Status: ${filters.analysis_status}`, onRemove: () => setParam("analysis_status", undefined) });
    if (filters.source) out.push({ key: "source", label: `Source: ${filters.source}`, onRemove: () => setParam("source", undefined) });
    if (filters.location) out.push({ key: "location", label: `📍 ${filters.location}`, onRemove: () => setParam("location", undefined) });
    if (filters.skill) out.push({ key: "skill", label: `Skill: ${filters.skill}`, onRemove: () => setParam("skill", undefined) });
    if (filters.tag) out.push({ key: "tag", label: `Tag: ${filters.tag}`, onRemove: () => setParam("tag", undefined) });
    if (getBoolean("applied") !== "any") out.push({ key: "applied", label: getBoolean("applied") === "yes" ? "Applied" : "Not applied", onRemove: () => setBoolean("applied", "any") });
    if (getBoolean("walkin") !== "any") out.push({ key: "walkin", label: getBoolean("walkin") === "yes" ? "Walk-in" : "Not walk-in", onRemove: () => setBoolean("walkin", "any") });
    if (filters.posted_after) out.push({ key: "posted_after", label: `After ${filters.posted_after}`, onRemove: () => setParam("posted_after", undefined) });
    if (filters.posted_before) out.push({ key: "posted_before", label: `Before ${filters.posted_before}`, onRemove: () => setParam("posted_before", undefined) });
    if (jd !== "any") out.push({ key: "jd", label: jd === "yes" ? "Has JD" : "No JD", onRemove: () => setJd("any") });
    if (notInterested !== "any") out.push({ key: "not_interested", label: notInterested === "yes" ? "Not interested" : "Interested", onRemove: () => setNotInterested("any") });
    if (appliedBy !== "any") out.push({ key: "applied_by", label: appliedBy === "user" ? "Applied by user" : "Applied by agent", onRemove: () => setAppliedBy("any") });
    if (activity !== "active") out.push({ key: "activity", label: activity === "stale" ? "Including stale jobs" : "Showing all activity", onRemove: () => setActivity("active") });
    return out;
  }, [filters, getBoolean, setBoolean, setParam, jd, setJd, notInterested, setNotInterested, appliedBy, setAppliedBy, activity, setActivity]);

  const pages = data?.pages ?? 0;
  const total = data?.total ?? 0;

  return (
    <div className="animate-page">
      <PageHeader
        title="Jobs"
        subtitle={
          <>
            {total > 0 ? (
              <>
                <span className="font-medium text-ink tabular-nums">{total}</span> jobs in your
                pipeline, newest first.{" "}
              </>
            ) : null}
            Data from <code className="text-[12px]">GET /jobs</code> — filters match the API exactly.
          </>
        }
        actions={<RefreshButton refreshing={jobsQuery.isFetching && !jobsQuery.isPending} onClick={() => void jobsQuery.refetch()} />}
      />

      {/* Chrome row: search + quick filters + drawer trigger */}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="min-w-56 flex-1 basis-56">
          <SearchInput
            value={searchDraft}
            onChange={setSearchDraft}
            placeholder="Search title, company, location…"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-40"><Select
            aria-label="Category"
            value={filters.category ?? ""}
            onChange={(e) => setParam("category", e.target.value || undefined)}
            options={enumOptions(CATEGORIES)}
          /></div>
          <div className="w-32"><Select
            aria-label="Work mode"
            value={filters.work_mode ?? ""}
            onChange={(e) => setParam("work_mode", e.target.value || undefined)}
            options={enumOptions(WORK_MODES)}
          /></div>
          <div className="w-32"><Select
            aria-label="Seniority"
            value={filters.seniority ?? ""}
            onChange={(e) => setParam("seniority", e.target.value || undefined)}
            options={enumOptions(SENIORITIES)}
          /></div>
          <div className="w-36"><Select
            aria-label="Analysis status"
            value={filters.analysis_status ?? ""}
            onChange={(e) => setParam("analysis_status", e.target.value || undefined)}
            options={[
              { value: "", label: "Any status" },
              ...ANALYSIS_STATUSES.map((s) => ({ value: s, label: s.charAt(0).toUpperCase() + s.slice(1) })),
            ]}
          /></div>
          {/* hidden on small screens to avoid overflow; drawer holds everything */}
          <Button
            size="sm"
            icon={<SlidersHorizontal size={14} aria-hidden="true" />}
            onClick={() => setDrawerOpen(true)}
            className="relative"
          >
            Filters
            {activeCount > 0 ? (
              <>
                <span className="tabular-nums text-text-muted">({activeCount})</span>
                <span
                  aria-hidden="true"
                  className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-brand"
                />
              </>
            ) : null}
          </Button>
        </div>
      </div>

      {/* Active chips */}
      {chips.length > 0 ? (
        <div className="mb-3">
          <ActiveFilterChips chips={chips} onClearAll={clearAll} />
        </div>
      ) : null}

      {/* Master-detail */}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(360px,420px)] xl:grid-cols-[minmax(0,1fr)_460px]">
        {/* List pane */}
        <div>
          {jobsQuery.isPending ? (
            <div className="space-y-3" aria-live="polite" aria-busy="true">
              {Array.from({ length: 5 }).map((_, i) => (
                <JobCardSkeleton key={i} />
              ))}
            </div>
          ) : jobsQuery.isError && !jobsQuery.data ? (
            <ErrorState
              message={(jobsQuery.error as ApiError).message}
              onRetry={() => void jobsQuery.refetch()}
              retrying={jobsQuery.isRefetching}
            />
          ) : items.length === 0 ? (
            <EmptyState
              title="No jobs found"
              description="Nothing matches the current filters. New jobs arrive here as scraper runs complete."
              action={
                chips.length > 0 ? (
                  <Button variant="primary" onClick={clearAll}>
                    Clear all filters
                  </Button>
                ) : null
              }
            />
          ) : (
            <div className="space-y-3">
              <div className="space-y-3">
                {items.map((job) => (
                  <JobCard
                    key={job.id}
                    job={job}
                    selected={selectedId === job.id}
                    onSelect={() =>
                      viewport === "mobile"
                        ? navigate(`/jobs/${job.id}`)
                        : setSelectedId(job.id)
                    }
                    onSkillClick={(skill) => setParam("skill", skill)}
                  />
                ))}
              </div>

              {/* Pagination footer (Stitch design: Page X of Y · N jobs + Prev/Next) */}
              <div className="flex items-center justify-between rounded-lg border border-hairline bg-surface px-4 py-3">
                <p className="text-[12px] tabular-nums text-text-secondary">
                  {data ? (
                    <>
                      Page <span className="font-medium text-ink">{data.page}</span> of{" "}
                      <span className="font-medium text-ink">{data.pages}</span> ·{" "}
                      <span className="font-medium text-ink">{data.total}</span> jobs
                    </>
                  ) : (
                    "—"
                  )}
                </p>
                <div className="flex gap-1.5">
                  <Button
                    size="sm"
                    aria-label="Previous page"
                    disabled={page <= 1}
                    icon={<ChevronLeft size={14} aria-hidden="true" />}
                    onClick={() => setPage(page - 1)}
                  >
                    Prev
                  </Button>
                  <Button
                    size="sm"
                    aria-label="Next page"
                    disabled={page >= pages}
                    onClick={() => setPage(page + 1)}
                  >
                    Next <ChevronRight size={14} aria-hidden="true" />
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Preview pane — hidden on mobile (list → full-screen detail) */}
        <div className="hidden lg:block lg:sticky lg:top-20 max-h-[calc(100dvh-6.5rem)] overflow-y-auto">
          <JobPreviewPane jobId={selectedId} />
        </div>
      </div>

      {/* Advanced filter drawer */}
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Advanced filters" variant={viewport === "mobile" ? "sheet" : "right"}>
        <FilterSection label="Employment type">
          <Select
            aria-label="Employment type"
            value={filters.employment_type ?? ""}
            onChange={(e) => setParam("employment_type", e.target.value || undefined)}
            options={enumOptions(EMPLOYMENT_TYPES)}
          />
        </FilterSection>
        <FilterSection label="Applied / walk-in">
          <div className="flex flex-col gap-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] text-ink">Applied</span>
              <TriStateSegments label="Applied" value={getBoolean("applied")} onChange={(v: TriState) => setBoolean("applied", v)} />
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] text-ink">Walk-in</span>
              <TriStateSegments label="Walk-in" value={getBoolean("walkin")} onChange={(v: TriState) => setBoolean("walkin", v)} />
            </div>
          </div>
        </FilterSection>
        <FilterSection label="JD status">
          <TriStateSegments label="JD" value={jd} onChange={(v: TriState) => setJd(v)} />
        </FilterSection>
        <FilterSection label="Not interested">
          <TriStateSegments label="Not interested" value={notInterested} onChange={(v: TriState) => setNotInterested(v)} />
        </FilterSection>
        <FilterSection label="Applied by">
          <Select
            aria-label="Applied by"
            value={appliedBy === "any" ? "" : appliedBy}
            onChange={(e) => setAppliedBy(e.target.value === "" ? "any" : (e.target.value as "user" | "agent"))}
            options={[
              { value: "", label: "Any" },
              { value: "user", label: "User" },
              { value: "agent", label: "Agent" },
            ]}
          />
        </FilterSection>
        <FilterSection label="Activity">
          <SegmentedControl
            ariaLabel="Activity"
            value={activity}
            onChange={(v) => setActivity(v as "active" | "stale" | "all")}
            options={[
              { value: "active", label: "Active" },
              { value: "stale", label: "Stale" },
              { value: "all", label: "All" },
            ]}
          />
        </FilterSection>
        <FilterSection label="Source">
          <Input
            aria-label="Source"
            placeholder="e.g. gmail"
            value={filters.source ?? ""}
            onChange={(e) => setParam("source", e.target.value || undefined)}
          />
        </FilterSection>
        <FilterSection label="Location">
          <Input
            aria-label="Location"
            placeholder="e.g. Bengaluru"
            value={filters.location ?? ""}
            onChange={(e) => setParam("location", e.target.value || undefined)}
          />
        </FilterSection>
        <FilterSection label="Skill / tag">
          <div className="flex gap-2">
            <Input
              aria-label="Skill"
              placeholder="Skill"
              value={filters.skill ?? ""}
              onChange={(e) => setParam("skill", e.target.value || undefined)}
            />
            <Input
              aria-label="Tag"
              placeholder="Tag"
              value={filters.tag ?? ""}
              onChange={(e) => setParam("tag", e.target.value || undefined)}
            />
          </div>
        </FilterSection>
        <FilterSection label="Posted date range">
          <div className="flex items-center gap-2">
            <Input
              aria-label="Posted after"
              type="date"
              value={filters.posted_after ?? ""}
              onChange={(e) => setParam("posted_after", e.target.value || undefined)}
            />
            <span className="text-[12px] text-text-muted">to</span>
            <Input
              aria-label="Posted before"
              type="date"
              value={filters.posted_before ?? ""}
              onChange={(e) => setParam("posted_before", e.target.value || undefined)}
            />
          </div>
        </FilterSection>
        <div className="flex justify-end gap-2 pt-4">
          <Button onClick={() => { clearAll(); toast("Filters cleared"); }}>Clear all</Button>
          <Button variant="primary" onClick={() => setDrawerOpen(false)}>
            Apply
          </Button>
        </div>
      </Drawer>
    </div>
  );
}
