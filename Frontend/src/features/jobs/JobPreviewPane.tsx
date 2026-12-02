import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ExternalLink,
  Link2,
  RotateCcw,
  CheckCircle2,
  Circle,
  Footprints,
} from "lucide-react";
import { useJob, useJobAnalysis, useMarkAppliedMutation, useMarkWalkinMutation, useResetAnalysisMutation } from "../../hooks/queries";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { SkillChip, TagChip } from "../../components/ui/Chips";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";
import { MetadataRow, MetadataGrid, display } from "../../components/domain/MetadataRow";
import { AnalysisStepper } from "../../components/domain/AnalysisStepper";
import { ErrorState } from "../../components/domain/States";
import { sanitizeJobDescription, formatDate, relativeTime } from "../../lib/format/format";
import { useToast } from "../../components/ui/Toast";
import type { ApiError } from "../../lib/api/http";

function ChipRow({ items, kind }: { items: string[]; kind: "skill" | "tag" }) {
  if (items.length === 0) return <p className="text-[13px] text-text-muted">—</p>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((v) =>
        kind === "skill" ? <SkillChip key={v} skill={v} /> : <TagChip key={v} tag={v} />,
      )}
    </div>
  );
}

function Card({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-hairline bg-surface p-4">
      <p className="microcaps mb-3">{label}</p>
      {children}
    </section>
  );
}

function PreviewSkeleton() {
  return (
    <div className="space-y-4 p-1">
      <Skeleton className="h-5 w-3/4" />
      <Skeleton className="h-4 w-1/2" />
      <div className="flex gap-2">
        <Skeleton className="h-6 w-16 rounded-full" />
        <Skeleton className="h-6 w-20 rounded-full" />
        <Skeleton className="h-6 w-14 rounded-full" />
      </div>
      <div className="flex gap-2">
        <Skeleton className="h-9 w-32" />
        <Skeleton className="h-9 w-28" />
      </div>
      <Card label="Classification">
        <MetadataGrid>
          <Skeleton className="h-4 w-24" />
          <Skeleton className="h-4 w-20" />
        </MetadataGrid>
      </Card>
      <Card label="Raw description">
        <div className="space-y-2">
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-11/12" />
          <Skeleton className="h-3 w-4/5" />
        </div>
      </Card>
    </div>
  );
}

/**
 * Master-detail preview pane (desktop/tablet right side). Fetches the full
 * job + analysis facts lazily on selection. All actions map 1:1 to backend
 * endpoints; nulls render as "—".
 */
export function JobPreviewPane({ jobId }: { jobId: number | null }) {
  const toast = useToast();
  const navigate = useNavigate();
  const jobQuery = useJob(jobId ?? 0, false);
  const analysisQuery = useJobAnalysis(jobId ?? 0, true);
  const markAppliedMutation = useMarkAppliedMutation(jobId ?? 0);
  const markWalkinMutation = useMarkWalkinMutation(jobId ?? 0);
  const resetMutation = useResetAnalysisMutation(jobId ?? 0);
  const [copied, setCopied] = useState(false);

  const markApplied = (vars: { value: boolean; applicationSource?: "user" | "agent" }) => {
    markAppliedMutation.mutate(vars, {
      onSuccess: () => toast(vars.value ? `Marked as applied${vars.applicationSource ? ` by ${vars.applicationSource}` : ""}` : "Unmarked as applied"),
      onError: (e) => toast(e.message, "error"),
    });
  };
  const markWalkin = (value: boolean) => {
    markWalkinMutation.mutate(value, {
      onSuccess: () => toast(value ? "Marked as walk-in" : "Unmarked as walk-in"),
      onError: (e) => toast(e.message, "error"),
    });
  };
  const resetAnalysis = () => {
    resetMutation.mutate(undefined, {
      onSuccess: () => toast("Analysis reset — job queued as pending"),
      onError: (e) => toast(e.message, "error"),
    });
  };

  if (jobId === null) {
    return (
      <div className="flex h-full min-h-64 flex-col items-center justify-center rounded-lg border border-dashed border-hairline bg-surface px-6 py-16 text-center">
        <p className="text-[14px] font-medium text-ink">Select a job</p>
        <p className="mt-1 max-w-xs text-[13px] leading-5 text-text-secondary">
          Pick a card to preview its structured intelligence and raw description.
        </p>
      </div>
    );
  }

  if (jobQuery.isPending) return <PreviewSkeleton />;

  if (jobQuery.isError) {
    const err = jobQuery.error as ApiError;
    return (
      <ErrorState
        title={err.status === 404 ? "Job not found" : "Couldn't load this job"}
        message={
          err.status === 404
            ? "This job may have been deleted or never existed in this workspace."
            : err.message
        }
        onRetry={jobQuery.refetch}
        retrying={jobQuery.isRefetching}
      />
    );
  }

  const job = jobQuery.data!;
  const analysis = analysisQuery.data;

  return (
    <div className="space-y-4">
      {/* Header */}
      <section className="rounded-lg border border-hairline bg-surface p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 className="text-[18px] font-semibold leading-6 tracking-[-0.01em] text-ink">
              {job.title ?? "Untitled role"}
            </h2>
            <p className="mt-1 truncate text-[13px] text-text-secondary">
              {job.company ?? "—"} · {job.location ?? "—"}
            </p>
          </div>
          <StatusBadge status={job.analysis_status} />
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {[job.work_mode, job.employment_type, job.seniority, job.category]
            .filter(Boolean)
            .map((pill) => (
              <span
                key={pill}
                className="rounded-full bg-surface-alt px-2.5 py-1 text-[12px] font-medium text-text-secondary"
              >
                {pill}
              </span>
            ))}
        </div>

        <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[12px] tabular-nums text-text-secondary">
          <span>Experience: {job.experience ?? "—"}</span>
          <span>Salary: {job.salary ?? "—"}</span>
        </p>

        {/* Actions */}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            variant={job.is_applied ? "secondary" : "primary"}
            size="sm"
            loading={markAppliedMutation.isPending}
            icon={
              job.is_applied ? (
                <CheckCircle2 size={15} className="text-success" aria-hidden="true" />
              ) : (
                <Circle size={15} aria-hidden="true" />
              )
            }
            onClick={() => markApplied({ value: job.is_applied ? false : true, applicationSource: job.application_source ?? "user" })}
          >
            {job.is_applied ? "Applied" : "Mark as Applied"}
          </Button>
          <Button
            size="sm"
            loading={markWalkinMutation.isPending}
            icon={<Footprints size={15} aria-hidden="true" />}
            onClick={() => markWalkin(job.is_walkin ? false : true)}
          >
            {job.is_walkin ? "Walk-in ✓" : "Mark Walk-in"}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            icon={<ExternalLink size={15} aria-hidden="true" />}
            onClick={() => window.open(job.url, "_blank", "noopener,noreferrer")}
          >
            Open original
          </Button>
          <Button
            size="sm"
            variant="ghost"
            icon={<Link2 size={15} aria-hidden="true" />}
            onClick={() => {
              void navigator.clipboard.writeText(job.url).then(
                () => {
                  setCopied(true);
                  window.setTimeout(() => setCopied(false), 1500);
                  toast("Link copied to clipboard");
                },
                () => toast("Couldn't copy the link", "error"),
              );
            }}
          >
            {copied ? "Copied" : "Copy link"}
          </Button>
        </div>
      </section>

      {/* Analysis strip */}
      <section className="rounded-lg border border-hairline bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <StatusBadge status={job.analysis_status} />
          </div>
          <div className="flex items-center gap-2">
            {job.analysis_status === "failed" && (
              <Button
                size="sm"
                variant="secondary"
                icon={<RotateCcw size={14} aria-hidden="true" />}
                loading={resetMutation.isPending}
                onClick={resetAnalysis}
              >
                Reset & retry
              </Button>
            )}
            <Button
              size="sm"
              variant="ghost"
              onClick={() => navigate(`/jobs/${job.id}`)}
            >
              View full page →
            </Button>
          </div>
        </div>
        <div className="mt-2 grid gap-x-8 sm:grid-cols-3">
          <p className="text-[12px] text-text-secondary">
            Version <span className="font-medium text-ink tabular-nums">{job.analysis_version ?? "—"}</span>
          </p>
          <p className="text-[12px] text-text-secondary">
            Attempts{" "}
            <span className="font-medium text-ink tabular-nums">{analysis?.analysis_attempts ?? "—"}</span>
          </p>
          <p className="text-[12px] text-text-secondary">
            Analyzed{" "}
            <span className="font-medium text-ink">{relativeTime(analysis?.analyzed_at ?? null) ?? "—"}</span>
          </p>
        </div>
        {job.analysis_error ? (
          <p className="mt-2 rounded-md bg-failed-soft px-2.5 py-1.5 text-[12px] leading-5 text-failed">
            {job.analysis_error}
          </p>
        ) : null}
        <div className="mt-3">
          <AnalysisStepper status={job.analysis_status} />
        </div>
      </section>

      {/* Intelligence cards */}
      <div className="grid gap-4 xl:grid-cols-2">
        <Card label="Classification">
          <MetadataGrid cols={2}>
            <MetadataRow label="Category" value={display(job.category)} />
            <MetadataRow label="Role" value={display(job.role)} />
            <MetadataRow label="Seniority" value={display(job.seniority)} />
            <MetadataRow label="Work mode" value={display(job.work_mode)} />
            <MetadataRow label="Employment" value={display(job.employment_type)} />
          </MetadataGrid>
        </Card>
        <Card label="Requirements">
          <div className="space-y-3">
            <div>
              <p className="mb-1.5 text-[12px] font-medium text-text-secondary">Skills</p>
              <ChipRow items={job.skills.slice(0, 8)} kind="skill" />
            </div>
            <MetadataRow
              label="Experience years"
              value={
                job.experience_min_years !== null || job.experience_max_years !== null
                  ? `${job.experience_min_years ?? "?"} – ${job.experience_max_years ?? "?"} (${display(job.experience_requirement)})`
                  : "—"
              }
            />
            <MetadataRow
              label="Education"
              value={
                job.education_level || job.degree || job.education_field
                  ? `${display(job.education_level)}${job.degree ? ` · ${job.degree}` : ""}${job.education_field ? `, ${job.education_field}` : ""} (${display(job.education_requirement)})`
                  : "—"
              }
            />
          </div>
        </Card>
      </div>

      <Card label="Tags & source">
        <div className="space-y-3">
          <ChipRow items={job.tags} kind="tag" />
          <MetadataGrid>
            <MetadataRow label="Source" value={display(job.source)} />
            <MetadataRow label="Posted" value={formatDate(job.posted_at)} />
            <MetadataRow label="Discovered" value={formatDate(job.discovered_at)} />
            <MetadataRow label="JD fetch" value={display(job.jd_fetch_status)} />
          </MetadataGrid>
        </div>
      </Card>

      {/* Raw JD — sanitized preview; authoritative text */}
      <Card label="Source original">
        <p className="max-h-24 overflow-hidden text-[13px] leading-6 text-ink [mask-image:linear-gradient(to_bottom,black_60%,transparent)]">
          {sanitizeJobDescription(job.description).slice(0, 320) || "—"}
        </p>
        {job.url ? (
          <button
            type="button"
            onClick={() => window.open(job.url, "_blank", "noopener,noreferrer")}
            className="mt-2 text-[12px] font-medium text-brand-hover underline-offset-2 hover:underline"
          >
            View full page ↗
          </button>
        ) : null}
      </Card>
    </div>
  );
}
