import { useState } from "react";
import { Database, SlidersHorizontal } from "lucide-react";
import { Button } from "../components/ui/Button";
import { Input, Select } from "../components/ui/Input";
import { StatusBadge } from "../components/ui/StatusBadge";
import { SkillChip, TagChip, FilterChip } from "../components/ui/Chips";
import { SegmentedControl } from "../components/ui/SegmentedControl";
import { Drawer } from "../components/ui/Drawer";
import { Modal } from "../components/ui/Modal";
import { ToastTrigger } from "./ToastTrigger";
import { Switch, Checkbox, Radio, InfoStrip } from "../components/ui/Controls";
import { Tooltip } from "../components/ui/Tooltip";
import { Skeleton, Spinner } from "../components/ui/Skeleton";
import { KpiCard } from "../components/domain/KpiCard";
import { ChartCard } from "../components/domain/ChartCard";
import { JobCard, JobCardSkeleton } from "../components/domain/JobCard";
import { MetadataRow, MetadataGrid, display } from "../components/domain/MetadataRow";
import { AnalysisStepper } from "../components/domain/AnalysisStepper";
import { EmptyState, ErrorState } from "../components/domain/States";
import { Pagination } from "../components/domain/Pagination";
import { PageHeader } from "../components/domain/PageHeader";
import { Wordmark } from "../components/domain/Wordmark";
import { RefreshButton, LiveChip } from "../components/domain/RefreshButton";
import { ActiveFilterChips, SearchInput, TriStateSegments, FilterSection } from "../components/domain/FilterPanel";
import { DataTable } from "../components/domain/DataTable";
import type { Job } from "../types/job";
import type { WorkerRun } from "../types/worker";

/**
 * Internal design-system gate page (§13). Route lives outside the main nav;
 * verify typography, colors, components, states, responsive behavior here.
 */

const SAMPLE_JOB: Job = {
  id: 0,
  title: "Senior Backend Engineer",
  company: "Stripe",
  location: "Bengaluru, India",
  experience: "4-6 years",
  salary: "₹35 - 50 LPA",
  description: "Design and scale distributed payment systems…",
  url: "https://example.com/job/1",
  source: "gmail",
  external_job_id: null,
  posted_at: null,
  discovered_at: null,
  is_applied: false,
  is_not_interested: false,
  application_source: null,
  applied_at: null,
  jd_fetched_at: null,
  jd_page_url: null,
  is_walkin: false,
  analysis_status: "completed",
  analysis_version: 1,
  analysis_error: null,
  category: "Backend",
  role: "Backend Engineer",
  seniority: "Senior",
  employment_type: "Full Time",
  work_mode: "Hybrid",
  city: "Bengaluru",
  state: "Karnataka",
  country: "India",
  education_level: null,
  degree: "B.Tech",
  education_field: "Computer Science",
  education_requirement: "required",
  experience_min_years: 4,
  experience_max_years: 6,
  experience_requirement: "required",
  jd_fetch_status: "fetched",
  jd_fetch_error: null,
  skills: ["Python", "Go", "PostgreSQL", "Kafka", "AWS"],
  tags: ["payments", "backend"],
};

const SAMPLE_RUN: WorkerRun = {
  id: 1,
  started_at: null,
  finished_at: null,
  status: "running",
  emails_found: 0,
  emails_processed: 0,
  emails_skipped: 0,
  emails_failed: 0,
  jobs_found: 0,
  jobs_created: 0,
  jobs_existing: 0,
  error_message: "IMAP connection timed out after 30 attempts",
};

export default function DesignGatePage() {
  const [seg, setSeg] = useState<"one" | "two" | "three">("one");
  const [search, setSearch] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [sw, setSw] = useState(false);
  const [cb, setCb] = useState(true);
  const [radio, setRadio] = useState("a");
  const [tri, setTri] = useState<"any" | "yes" | "no">("any");

  return (
    <div className="space-y-10">
      <PageHeader
        title="Design system gate"
        subtitle="Internal preview of every primitive and domain component. Verify tokens, states and responsive behavior. Not exposed in navigation."
        actions={
          <>
            <LiveChip label="Live · just now" />
            <RefreshButton onClick={() => undefined} />
          </>
        }
      />

      <section>
        <p className="microcaps mb-3">Typography & color tokens</p>
        <div className="rounded-lg border border-hairline bg-surface p-5">
          <p className="text-[24px] font-semibold text-ink">headline-lg · 24px</p>
          <p className="mt-1 text-[15px] font-semibold text-ink">headline-sm · 15px</p>
          <p className="mt-1 text-[14px] text-text-secondary">body · 14px secondary text</p>
          <p className="mt-1 text-[13px] text-ink">body-sm · 13px ink text with tabular 123,456</p>
          <p className="microcaps mt-1">microcaps label</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {["canvas", "surface", "surface-alt", "hairline", "ink"].map(
              (c) => (
                <div key={c} className="text-center">
                  <div
                    className="h-10 w-16 rounded-md border border-hairline"
                    style={{ backgroundColor: `var(--color-${c})` }}
                  />
                  <p className="mt-1 text-[10px] text-text-muted">{c}</p>
                </div>
              ),
            )}
            {["brand", "brand-hover", "secondary", "processing", "success", "failed", "walkin"].map(
              (c) => (
                <div key={c} className="text-center">
                  <div
                    className="h-10 w-16 rounded-md border border-hairline"
                    style={{
                      backgroundColor:
                        c === "secondary" ? "var(--color-brand-secondary)" : `var(--color-${c})`,
                    }}
                  />
                  <p className="mt-1 text-[10px] text-text-muted">{c}</p>
                </div>
              ),
            )}
          </div>
        </div>
      </section>

      <section>
        <p className="microcaps mb-3">Buttons & inputs</p>
        <div className="space-y-4 rounded-lg border border-hairline bg-surface p-5">
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="primary">Primary</Button>
            <Button>Secondary</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="danger">Delete</Button>
            <Button loading>Loading</Button>
            <Button size="sm">Small</Button>
            <Button disabled>Disabled</Button>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Input placeholder="Text input" className="max-w-64" />
            <Input invalid placeholder="Invalid input" className="max-w-64" />
            <Select
              className="max-w-48"
              placeholder="Select…"
              options={[
                { value: "a", label: "Option A" },
                { value: "b", label: "Option B" },
              ]}
            />
            <SearchInput value={search} onChange={setSearch} onClear={() => setSearch("")} />
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <Switch checked={sw} onChange={setSw} label="Switch" />
            <Checkbox checked={cb} onChange={setCb} label="Checkbox" count={12} />
            <Radio checked={radio === "a"} onChange={() => setRadio("a")} label="Radio A" />
            <Radio checked={radio === "b"} onChange={() => setRadio("b")} label="Radio B" />
          </div>
          <div className="flex flex-wrap gap-3">
            <TriStateSegments value={tri} onChange={setTri} label="Applied filter" />
            <SegmentedControl
              ariaLabel="Demo segmented"
              value={seg}
              onChange={setSeg}
              options={[
                { value: "one", label: "One" },
                { value: "two", label: "Two" },
                { value: "three", label: "Three" },
              ]}
            />
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <SkillChip skill="Python" onSelect={() => undefined} />
            <SkillChip skill="Go" />
            <TagChip tag="payments" onSelect={() => undefined} />
            <FilterChip label="Backend" onRemove={() => undefined} />
            <Tooltip label="Tooltip on the right">
              <Button size="sm" icon={<SlidersHorizontal size={14} aria-hidden="true" />}>
                Hover
              </Button>
            </Tooltip>
          </div>
        </div>
      </section>

      <section>
        <p className="microcaps mb-3">Status system</p>
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-hairline bg-surface p-5">
          {(["pending", "processing", "completed", "failed", "applied", "walkin", "running"] as const).map(
            (s) => (
              <StatusBadge key={s} status={s} />
            ),
          )}
          <StatusBadge status="completed" size="sm" label="Small badge" />
          <Spinner />
          <Skeleton className="h-4 w-40" />
        </div>
      </section>

      <section>
        <p className="microcaps mb-3">KPIs & charts</p>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Total jobs" value={131} hint="+12 in last 7 days" accent="brand" />
          <KpiCard label="Applied" value={4} accent="success" />
          <KpiCard label="Processing" value={2} accent="processing" />
          <KpiCard label="Failed" value={1} accent="failed" />
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <ChartCard title="Jobs over time" subtitle="Derived from GET /jobs discovered_at">
            <div className="flex h-40 items-end gap-1.5" aria-hidden="true">
              {[4, 8, 3, 12, 7, 15, 10].map((h, i) => (
                <div
                  key={i}
                  className="flex-1 rounded-t-md bg-brand"
                  style={{ height: `${(h / 15) * 100}%` }}
                />
              ))}
            </div>
          </ChartCard>
          <ChartCard title="Analysis status" subtitle="GET /jobs/analysis/stats">
            <div className="flex h-40 items-end gap-1.5" aria-hidden="true">
              {[
                { v: 120, c: "bg-pending" },
                { v: 2, c: "bg-processing" },
                { v: 6, c: "bg-success" },
                { v: 3, c: "bg-failed" },
              ].map((b, i) => (
                <div
                  key={i}
                  className={`flex-1 rounded-t-md ${b.c}`}
                  style={{ height: `${(b.v / 120) * 100}%` }}
                />
              ))}
            </div>
          </ChartCard>
        </div>
      </section>

      <section>
        <p className="microcaps mb-3">Cards, metadata, states</p>
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="space-y-3">
            <JobCard job={SAMPLE_JOB} selected />
            <JobCard job={SAMPLE_JOB} />
            <JobCardSkeleton />
          </div>
          <div className="space-y-3">
            <div className="rounded-lg border border-hairline bg-surface p-5">
              <MetadataGrid>
                <MetadataRow label="Company" value="Stripe" />
                <MetadataRow label="Experience" value="4–6 years" />
                <MetadataRow label="Salary" value={display("₹35 - 50 LPA")} />
                <MetadataRow label="Education" value={display(null)} />
              </MetadataGrid>
            </div>
            <AnalysisStepper status="processing" />
            <AnalysisStepper status="failed" />
            <EmptyState
              title="No jobs yet"
              description="Run a scrape from the Runs page to fill your pipeline."
              action={<Button variant="primary">Run scrape</Button>}
            />
            <ErrorState message="Can't reach the backend — connection refused on :8000." onRetry={() => undefined} />
          </div>
        </div>
      </section>

      <section>
        <p className="microcaps mb-3">Table, pagination, overlays</p>
        <DataTable
          columns={[
            { key: "id", header: "Run", cell: (r: WorkerRun) => `#${r.id}` },
            { key: "st", header: "Status", cell: (r: WorkerRun) => <StatusBadge status={r.status} /> },
            { key: "jobs", header: "New jobs", align: "right", cell: (r: WorkerRun) => r.jobs_created },
            {
              key: "err",
              header: "Error",
              hideBelowLg: true,
              cell: (r: WorkerRun) => r.error_message ?? "—",
            },
          ]}
          rows={[SAMPLE_RUN, SAMPLE_RUN]}
        />
        <div className="mt-3">
          <Pagination data={{ page: 3, pages: 66, total: 131, page_size: 2 }} onPage={() => undefined} />
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button onClick={() => setDrawerOpen(true)}>Open drawer</Button>
          <Button onClick={() => setModalOpen(true)}>Open modal</Button>
          <ToastTrigger />
        </div>
        <div className="mt-3">
          <ActiveFilterChips
            chips={[
              { key: "a", label: "Backend", onRemove: () => undefined },
              { key: "b", label: "Remote", onRemove: () => undefined },
            ]}
            onClearAll={() => undefined}
          />
        </div>
        <div className="mt-3">
          <InfoStrip icon={<Database size={14} aria-hidden="true" />}>
            Info strip · POST /worker/scrape can take several minutes; progress is shown via the run
            row.
          </InfoStrip>
        </div>
      </section>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Advanced filters" variant="sheet">
        <FilterSection label="Categories">
          <Checkbox checked={cb} onChange={setCb} label="Backend" count={12} />
          <Checkbox checked={cb} onChange={setCb} label="Frontend" count={4} />
        </FilterSection>
        <FilterSection label="Applied">
          <TriStateSegments value={tri} onChange={setTri} label="Applied filter" />
        </FilterSection>
      </Drawer>
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Confirm deletion"
        footer={
          <>
            <Button onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button variant="danger">Delete</Button>
          </>
        }
      >
        This deletes the job permanently. Use a disposable record in real flows.
      </Modal>

      <section>
        <p className="microcaps mb-3">Wordmark</p>
        <div className="flex items-center gap-8 rounded-lg border border-hairline bg-surface p-5">
          <Wordmark size="lg" />
          <Wordmark collapsed />
        </div>
      </section>
    </div>
  );
}
