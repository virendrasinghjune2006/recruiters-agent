import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowRight, Search } from "lucide-react";
import { useAllJobs } from "../dashboard/use-aggregates";
import { countBy, type SkillCount } from "../dashboard/use-aggregates";
import { PageHeader } from "../../components/domain/PageHeader";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Input } from "../../components/ui/Input";
import { Skeleton } from "../../components/ui/Skeleton";
import { InfoStrip } from "../../components/ui/Controls";
import { RefreshButton } from "../../components/domain/RefreshButton";
import { EmptyState } from "../../components/domain/States";

type View = "skills" | "tags";

interface TaxonomyCardProps {
  name: string;
  count: number;
  maxCount: number;
  sampleJobs: { id: number; title: string | null }[];
  exploreHref: string;
}

function TaxonomyCard({ name, count, maxCount, sampleJobs, exploreHref }: TaxonomyCardProps) {
  return (
    <article className="flex flex-col rounded-lg border border-hairline bg-surface p-4 transition-colors duration-(--motion-fast) hover:border-hairline-strong">
      <div className="flex items-start justify-between gap-2">
        <h3 className="text-[14px] font-semibold text-ink">{name}</h3>
        <span className="shrink-0 rounded-full bg-surface-alt px-2 py-0.5 text-[11px] font-medium tabular-nums text-text-muted">
          {count} {count === 1 ? "job" : "jobs"}
        </span>
      </div>
      <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-surface-alt">
        <div className="h-full rounded-full bg-brand transition-[width]" style={{ width: `${maxCount > 0 ? (count / maxCount) * 100 : 0}%` }} />
      </div>
      {sampleJobs.length > 0 ? (
        <ul className="mt-3 space-y-1">
          {sampleJobs.slice(0, 2).map((j) => (
            <li key={j.id} className="truncate text-[12px] text-text-secondary">
              <Link to={`/jobs/${j.id}`} className="underline-offset-2 hover:text-brand-hover hover:underline">
                {j.title ?? "Untitled role"}
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
      <Link
        to={exploreHref}
        className="mt-auto inline-flex items-center gap-1 pt-3 text-[12px] font-medium text-brand-hover underline-offset-2 hover:underline"
      >
        Explore {count} {count === 1 ? "job" : "jobs"} <ArrowRight size={12} aria-hidden="true" />
      </Link>
    </article>
  );
}

function CardSkeletons() {
  return (
    <>
      {Array.from({ length: 8 }).map((_, i) => (
        <div key={i} className="rounded-lg border border-hairline bg-surface p-4">
          <Skeleton className="h-4 w-28" />
          <Skeleton className="mt-3 h-1.5 w-full" />
          <Skeleton className="mt-3 h-3 w-36" />
          <Skeleton className="mt-3 h-3 w-28" />
        </div>
      ))}
    </>
  );
}

/**
 * Skills & Tags (§26) — client-side taxonomy aggregation. No master-list
 * endpoints exist in the backend; counts derive from `GET /jobs` payloads.
 */
export default function SkillsPage() {
  const [params] = useSearchParams();
  const [view, setView] = useState<View>(params.get("view") === "tags" ? "tags" : "skills");
  const [query, setQuery] = useState("");
  const aggregates = useAllJobs(true);

  const all = useMemo(() => aggregates.data ?? [], [aggregates.data]);

  const counts: SkillCount[] = useMemo(() => {
    if (view === "skills") return countBy(all, (j) => (j.skills.length ? j.skills : null));
    return countBy(all, (j) => (j.tags.length ? j.tags : null));
  }, [all, view]);

  const skillTotal = useMemo(() => countBy(all, (j) => (j.skills.length ? j.skills : null)).length, [all]);
  const tagTotal = useMemo(() => countBy(all, (j) => (j.tags.length ? j.tags : null)).length, [all]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? counts.filter((c) => c.name.toLowerCase().includes(q)) : counts;
  }, [counts, query]);

  const jobsIndex = useMemo(() => {
    const map = new Map<string, { id: number; title: string | null }[]>();
    for (const job of all) {
      const skills = view === "skills" ? job.skills : job.tags;
      for (const raw of skills) {
        const name = raw.trim();
        if (!name) continue;
        const arr = map.get(name) ?? [];
        if (arr.length < 4) arr.push({ id: job.id, title: job.title });
        map.set(name, arr);
      }
    }
    return map;
  }, [all, view]);

  const maxCount = filtered[0]?.count ?? 0;

  return (
    <div className="animate-page">
      <PageHeader
        title="Skills & Tags"
        subtitle={
          <>
            Taxonomy derived client-side from job payloads — the backend has no master-list
            endpoints (contract §18). {aggregates.isPending ? "Loading…" : `${counts.length} ${view === "skills" ? "skills" : "tags"} · across ${all.length} jobs`}
          </>
        }
        actions={<RefreshButton refreshing={aggregates.isFetching} onClick={() => void aggregates.refetch()} />}
      />

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <SegmentedControl
          ariaLabel="Skills or tags view"
          value={view}
          onChange={(v) => {
            setView(v as View);
            setQuery("");
          }}
          options={[
            { value: "skills", label: `Skills (${skillTotal})` },
            { value: "tags", label: `Tags (${tagTotal})` },
          ]}
        />
        <div className="relative min-w-52 flex-1 basis-52">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" aria-hidden="true" />
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label={`Filter ${view}`}
            placeholder={`Filter ${view}…`}
            className="pl-8"
          />
        </div>
      </div>

      {view === "tags" ? (
        <div className="mb-4">
          <InfoStrip>
            Tags are a controlled vocabulary — additions come from analysis, not user input.
            Filter jobs using <code>?tag=&lt;name&gt;</code>.
          </InfoStrip>
        </div>
      ) : null}

      {aggregates.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          <CardSkeletons />
        </div>
      ) : aggregates.isError ? (
        <EmptyState title="Couldn't load the taxonomy" description={(aggregates.error as Error).message} />
      ) : filtered.length === 0 ? (
        <EmptyState
          title={(query ? `No ${view} match “${query}”` : `No ${view} available`)}
          description={
            query
              ? "Try a different search term."
              : `${view === "skills" ? "Skills" : "Tags"} appear here after analysis completes. The analyzer extracts and normalizes them from raw JDs.`
          }
          action={
            view === "skills" && !query ? (
              <Link
                to="/analysis"
                className="inline-flex h-9 items-center rounded-md border border-hairline bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-canvas"
              >
                Open Analysis →
              </Link>
            ) : null
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {filtered.map((c) => (
            <TaxonomyCard
              key={`${view}-${c.name}`}
              name={c.name}
              count={c.count}
              maxCount={maxCount}
              sampleJobs={(jobsIndex.get(c.name) ?? [])}
              exploreHref={`/jobs?${view === "skills" ? "skill" : "tag"}=${encodeURIComponent(c.name)}`}
            />
          ))}
        </div>
      )}

      {params.get("view") === "tags" && view !== "tags" ? null : null}
    </div>
  );
}
