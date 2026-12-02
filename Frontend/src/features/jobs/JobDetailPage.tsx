import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Circle,
  ExternalLink,
  EyeOff,
  Footprints,
  Link2,
  RotateCcw,
  Trash2,
} from "lucide-react";
import {
  useJob,
  useJobAnalysis,
  useMarkAppliedMutation,
  useMarkWalkinMutation,
  useMarkNotInterestedMutation,
  useResetAnalysisMutation,
  useDeleteJobMutation,
} from "../../hooks/queries";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Button } from "../../components/ui/Button";
import { SkillChip, TagChip } from "../../components/ui/Chips";
import { Skeleton } from "../../components/ui/Skeleton";
import { Modal } from "../../components/ui/Modal";
import { MetadataRow, MetadataGrid, display } from "../../components/domain/MetadataRow";
import { AnalysisStepper } from "../../components/domain/AnalysisStepper";
import { ErrorState } from "../../components/domain/States";
import { sanitizeJobDescription, formatDate, relativeTime } from "../../lib/format/format";
import { useToast } from "../../components/ui/Toast";
import type { ApiError } from "../../lib/api/http";

function Card({ label, children, className = "" }: { label: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-hairline bg-surface p-5 ${className}`}>
      <p className="microcaps mb-3">{label}</p>
      {children}
    </section>
  );
}

function DetailSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-5 w-24" />
      <div className="rounded-lg border border-hairline bg-surface p-5">
        <Skeleton className="h-7 w-2/3" />
        <Skeleton className="mt-2 h-4 w-1/3" />
        <div className="mt-3 flex gap-2">
          <Skeleton className="h-6 w-16 rounded-full" />
          <Skeleton className="h-6 w-20 rounded-full" />
        </div>
        <div className="mt-4 flex gap-2">
          <Skeleton className="h-9 w-36" />
          <Skeleton className="h-9 w-28" />
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Skeleton className="h-48" />
        <Skeleton className="h-48" />
      </div>
      <Skeleton className="h-64" />
    </div>
  );
}

/** Job Detail — full-page master view (/jobs/:id), also the mobile target. */
export default function JobDetailPage() {
  const { id } = useParams();
  const jobId = Number(id);
  const navigate = useNavigate();
  const toast = useToast();

  const jobQuery = useJob(jobId, false);
  const analysisQuery = useJobAnalysis(jobId, true);
  const markApplied = useMarkAppliedMutation(jobId);
  const markWalkin = useMarkWalkinMutation(jobId);
  const markNotInterested = useMarkNotInterestedMutation(jobId);
  const resetMutation = useResetAnalysisMutation(jobId);
  const deleteMutation = useDeleteJobMutation();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!Number.isFinite(jobId) || jobId <= 0) {
    return <ErrorState title="Bad address" message={`“${id}” is not a valid job id.`} />;
  }

  if (jobQuery.isPending) return <DetailSkeleton />;

  if (jobQuery.isError) {
    const err = jobQuery.error as ApiError;
    return (
      <div className="space-y-4">
        <BackLink />
        <ErrorState
          title={err.status === 404 ? "Job not found" : "Couldn't load this job"}
          message={err.status === 404 ? "It may have been deleted, or the link is stale." : err.message}
          onRetry={() => void jobQuery.refetch()}
          retrying={jobQuery.isRefetching}
        />
      </div>
    );
  }

  const job = jobQuery.data!;
  const jd = sanitizeJobDescription(job.description);

  return (
    <div className="animate-page space-y-4">
      <div className="flex items-center justify-between gap-3">
        <Link
          to="/jobs"
          className="inline-flex items-center gap-1.5 rounded-md px-1 py-1 text-[13px] font-medium text-text-secondary transition-colors hover:text-ink"
        >
          <ArrowLeft size={15} aria-hidden="true" /> All jobs
        </Link>
        <StatusBadge status={job.analysis_status} />
      </div>

      {/* Identity + actions */}
      <section className="rounded-lg border border-hairline bg-surface p-5">
        <h1 className="text-[24px] font-semibold leading-8 tracking-[-0.01em] text-ink">
          {job.title ?? "Untitled role"}
        </h1>
        <p className="mt-1 text-[14px] text-text-secondary">
          {job.company ?? "—"} · {job.location ?? "—"} · {job.source ?? "—"}
        </p>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {[job.work_mode, job.employment_type, job.seniority, job.category]
            .filter(Boolean)
            .map((pill) => (
              <span key={pill} className="rounded-full bg-surface-alt px-2.5 py-1 text-[12px] font-medium text-text-secondary">
                {pill}
              </span>
            ))}
        </div>
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[13px] tabular-nums text-text-secondary">
          <span>Experience: {job.experience ?? "—"}</span>
          <span>Salary: {job.salary ?? "—"}</span>
          <span>Posted: {formatDate(job.posted_at)}</span>
          <span>Discovered: {formatDate(job.discovered_at)}</span>
        </p>

        {(job.is_applied || job.is_not_interested) ? (
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
            {job.is_applied ? (
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={14} className="text-success" aria-hidden="true" />
                Applied by {job.application_source ?? "user"}
              </span>
            ) : null}
            {job.is_not_interested ? (
              <span className="inline-flex items-center gap-1.5 text-failed">
                <EyeOff size={14} aria-hidden="true" />
                Not interested
              </span>
            ) : null}
          </div>
        ) : null}

        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            variant={job.is_applied ? "secondary" : "primary"}
            icon={job.is_applied ? <CheckCircle2 size={15} className="text-success" aria-hidden="true" /> : <Circle size={15} aria-hidden="true" />}
            loading={markApplied.isPending}
            onClick={() =>
              markApplied.mutate({
                value: !job.is_applied,
                applicationSource: job.application_source ?? "user",
              }, {
                onSuccess: () =>
                  toast(
                    !job.is_applied
                      ? "Marked as applied"
                      : "Unmarked as applied",
                  ),
                onError: (e) => toast(e.message, "error"),
              })
            }
          >
            {job.is_applied ? "Applied" : "Mark as Applied"}
          </Button>
          <Button
            variant={job.is_walkin ? "secondary" : "ghost"}
            icon={<Footprints size={15} aria-hidden="true" />}
            loading={markWalkin.isPending}
            onClick={() =>
              markWalkin.mutate(!job.is_walkin, {
                onSuccess: () => toast(!job.is_walkin ? "Marked as walk-in" : "Unmarked as walk-in"),
                onError: (e) => toast(e.message, "error"),
              })
            }
          >
            {job.is_walkin ? "Walk-in ✓" : "Mark Walk-in"}
          </Button>
          <Button
            variant={job.is_not_interested ? "secondary" : "ghost"}
            icon={<EyeOff size={15} aria-hidden="true" />}
            loading={markNotInterested.isPending}
            onClick={() =>
              markNotInterested.mutate(!job.is_not_interested, {
                onSuccess: () => toast(!job.is_not_interested ? "Marked as not interested" : "Marked as interested"),
                onError: (e) => toast(e.message, "error"),
              })
            }
          >
            {job.is_not_interested ? "Not interested ✓" : "Mark Not Interested"}
          </Button>
          <Button variant="ghost" icon={<ExternalLink size={15} aria-hidden="true" />} onClick={() => window.open(job.url, "_blank", "noopener,noreferrer")}>
            Open original
          </Button>
          <Button
            variant="ghost"
            icon={<Link2 size={15} aria-hidden="true" />}
            onClick={() =>
              void navigator.clipboard.writeText(job.url).then(
                () => {
                  setCopied(true);
                  window.setTimeout(() => setCopied(false), 1500);
                  toast("Link copied to clipboard");
                },
                () => toast("Couldn't copy the link", "error"),
              )
            }
          >
            {copied ? "Copied" : "Copy link"}
          </Button>
          <Button
            variant="ghost"
            className="!text-failed hover:!bg-failed-soft"
            icon={<Trash2 size={15} aria-hidden="true" />}
            onClick={() => setConfirmDelete(true)}
          >
            Delete
          </Button>
        </div>
      </section>

      {/* Analysis facts */}
      <section className="rounded-lg border border-hairline bg-surface p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <p className="microcaps">Analysis</p>
          <Button
            size="sm"
            variant="secondary"
            icon={<RotateCcw size={14} aria-hidden="true" />}
            loading={resetMutation.isPending}
            onClick={() =>
              resetMutation.mutate(undefined, {
                onSuccess: () => toast("Analysis reset — queued as pending"),
                onError: (e) => toast(e.message, "error"),
              })
            }
          >
            Reset & retry
          </Button>
        </div>
        <AnalysisStepper status={job.analysis_status} />
        <div className="mt-3 grid gap-x-8 sm:grid-cols-2">
          <MetadataRow label="Version" value={display(job.analysis_version)} />
          <MetadataRow label="Attempts" value={display(analysisQuery.data?.analysis_attempts)} />
          <MetadataRow label="Analyzed" value={relativeTime(analysisQuery.data?.analyzed_at ?? null) ?? "—"} />
          <MetadataRow label="JD fetch" value={display(job.jd_fetch_status)} />
          <MetadataRow label="JD fetched via" value={job.jd_fetched_at ? (relativeTime(job.jd_fetched_at) ?? "—") : "—"} />
        </div>
        {analysisQuery.data?.analysis_error ?? job.analysis_error ? (
          <p className="mt-2 rounded-md bg-failed-soft px-2.5 py-1.5 text-[12px] leading-5 text-failed">
            {analysisQuery.data?.analysis_error ?? job.analysis_error}
          </p>
        ) : null}
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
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
              {job.skills.length === 0 ? (
                <p className="text-[13px] text-text-muted">—</p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {job.skills.map((s) => (
                    <SkillChip key={s} skill={s} onSelect={(skill) => navigate(`/jobs?skill=${encodeURIComponent(skill)}`)} />
                  ))}
                </div>
              )}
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

      <Card label="Tags">
        {job.tags.length === 0 ? (
          <p className="text-[13px] text-text-muted">—</p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {job.tags.map((t) => (
              <TagChip key={t} tag={t} onSelect={(tag) => navigate(`/jobs?tag=${encodeURIComponent(tag)}`)} />
            ))}
          </div>
        )}
      </Card>

      {/* Raw JD — sanitized, full text */}
      <Card label="Source original">
        {jd ? (
          <p className="whitespace-pre-line text-[13px] leading-6 text-ink">{jd}</p>
        ) : (
          <p className="text-[13px] text-text-muted">No description captured for this job.</p>
        )}
        {job.jd_fetch_error ? (
          <p className="mt-2 rounded-md bg-processing-soft px-2.5 py-1.5 text-[12px] text-processing">
            Fetch error: {job.jd_fetch_error}
          </p>
        ) : null}
      </Card>

      <Modal
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        title="Delete this job?"
        footer={
          <>
            <Button onClick={() => setConfirmDelete(false)}>Cancel</Button>
            <Button
              variant="danger"
              loading={deleteMutation.isPending}
              onClick={() =>
                deleteMutation.mutate(jobId, {
                  onSuccess: () => {
                    toast("Job deleted");
                    setConfirmDelete(false);
                    navigate("/jobs");
                  },
                  onError: (e) => {
                    toast(e.message, "error");
                    setConfirmDelete(false);
                  },
                })
              }
            >
              Delete permanently
            </Button>
          </>
        }
      >
        This removes the job and its analysis history from the workspace. This action can't be
        undone.
      </Modal>
    </div>
  );
}

function BackLink() {
  return (
    <Link
      to="/jobs"
      className="inline-flex items-center gap-1.5 rounded-md px-1 py-1 text-[13px] font-medium text-text-secondary transition-colors hover:text-ink"
    >
      <ArrowLeft size={15} aria-hidden="true" /> All jobs
    </Link>
  );
}
