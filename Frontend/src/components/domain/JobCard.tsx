import { Briefcase, Building2, MapPin, Clock3 } from "lucide-react";
import type { Job } from "../../types/job";
import { relativeTime } from "../../lib/format/format";
import { StatusBadge } from "../ui/StatusBadge";
import { SkillChip } from "../ui/Chips";

const ELLIPSIS = "…";

/** Discovered within the last 48h → fresh dot (derived from API fields). */
function isFresh(job: Job): boolean {
  const ts = job.discovered_at ?? job.posted_at;
  if (!ts) return false;
  const t = new Date(ts).getTime();
  return !Number.isNaN(t) && Date.now() - t < 48 * 3600_000;
}

function clamp(text: string | null, max: number): string {
  if (!text) return "—";
  return text.length > max ? `${text.slice(0, max).trimEnd()}${ELLIPSIS}` : text;
}

/**
 * JobCard — list/card view tile. `selected` highlights master-detail
 * selection; `onSelect`/`onOpen` optional interactions.
 */
export function JobCard({
  job,
  selected = false,
  onSelect,
  onSkillClick,
}: {
  job: Job;
  selected?: boolean;
  onSelect?: () => void;
  onSkillClick?: (skill: string) => void;
}) {
  const fresh = isFresh(job);
  const Wrapper = onSelect ? "button" : "div";
  return (
    <Wrapper
      {...(onSelect
        ? { type: "button" as const, onClick: onSelect, "aria-pressed": selected }
        : {})}
      className={`block w-full rounded-lg border bg-surface p-4 text-left transition-all duration-(--motion-fast) ${
        selected
          ? "border-brand shadow-card"
          : "border-hairline hover:border-hairline-strong hover:shadow-card"
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="flex items-center gap-1.5 truncate text-[14px] font-semibold text-ink">
            {job.title ?? "Untitled role"}
            {fresh ? (
              <span
                className="h-1.5 w-1.5 shrink-0 rounded-full bg-brand-accent"
                title="Newly discovered"
                aria-label="Newly discovered"
              />
            ) : null}
          </h3>
          <p className="mt-0.5 flex items-center gap-1.5 text-[12px] text-text-secondary">
            <Building2 size={12} className="shrink-0 text-text-muted" aria-hidden="true" />
            <span className="truncate">{job.company ?? "—"}</span>
          </p>
        </div>
        <StatusBadge status={job.analysis_status} size="sm" />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-text-secondary">
        <span className="inline-flex items-center gap-1.5">
          <MapPin size={12} className="text-text-muted" aria-hidden="true" />
          {job.location ?? "—"}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Briefcase size={12} className="text-text-muted" aria-hidden="true" />
          {job.work_mode ?? "—"}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <Clock3 size={12} className="text-text-muted" aria-hidden="true" />
          {relativeTime(job.posted_at ?? job.discovered_at) ?? "—"}
        </span>
      </div>

      {job.skills.length > 0 ? (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {job.skills.slice(0, 4).map((s) => (
            <SkillChip key={s} skill={s} size="sm" onSelect={onSkillClick} />
          ))}
          {job.skills.length > 4 ? (
            <span className="self-center text-[11px] font-medium text-text-muted">
              +{job.skills.length - 4}
            </span>
          ) : null}
        </div>
      ) : (
        <p className="mt-3 truncate text-[12px] text-text-muted">
          {clamp(job.description, 80)}
        </p>
      )}

      {(job.is_applied || job.is_walkin || job.is_not_interested) && (
        <div className="mt-3 flex gap-1.5">
          {job.is_applied ? <StatusBadge status="applied" size="sm" /> : null}
          {job.is_walkin ? <StatusBadge status="walkin" size="sm" /> : null}
          {job.is_not_interested ? <StatusBadge status="not_interested" size="sm" /> : null}
        </div>
      )}
    </Wrapper>
  );
}

/** Skeleton twin of JobCard for loading states. */
export function JobCardSkeleton() {
  return (
    <div className="rounded-lg border border-hairline bg-surface p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="h-4 w-2/3 rounded-md bg-surface-alt animate-shimmer" />
          <div className="h-3 w-1/3 rounded-md bg-surface-alt animate-shimmer" />
        </div>
        <div className="h-5 w-20 rounded-full bg-surface-alt animate-shimmer" />
      </div>
      <div className="mt-4 h-3 w-1/2 rounded-md bg-surface-alt animate-shimmer" />
      <div className="mt-3 h-3 w-3/4 rounded-md bg-surface-alt animate-shimmer" />
    </div>
  );
}
