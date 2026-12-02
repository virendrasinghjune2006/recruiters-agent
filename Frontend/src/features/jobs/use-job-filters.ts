import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import type { TriState } from "../../components/domain/FilterPanel";

/**
 * Filter state for the Job Explorer, synchronized to the URL (shareable
 * links like /jobs?skill=Python work — required by SkillChip navigation).
 * Any filter change resets to page 1.
 */

export interface JobExplorerFilters extends Record<string, string | undefined> {
  search?: string;
  category?: string;
  work_mode?: string;
  seniority?: string;
  employment_type?: string;
  analysis_status?: string;
  source?: string;
  location?: string;
  skill?: string;
  tag?: string;
  posted_after?: string;
  posted_before?: string;
}

export type BooleanFilterKey = "applied" | "walkin";

const BOOL_KEYS: BooleanFilterKey[] = ["applied", "walkin"];

const ACTIVITY_VALUES = ["active", "stale", "all"] as const;
type Activity = (typeof ACTIVITY_VALUES)[number];

function triFromParam(
  searchParams: URLSearchParams,
  key: string,
): TriState {
  const v = searchParams.get(key);
  return v === "true" ? "yes" : v === "false" ? "no" : "any";
}

function paramFromTri(v: TriState): string | undefined {
  if (v === "any") return undefined;
  return v === "yes" ? "true" : "false";
}

/** Who applied — "any" | "user" | "agent". */
type AppliedBy = "any" | "user" | "agent";

export function useJobFilters() {
  const [searchParams, setSearchParams] = useSearchParams();

  const filters = useMemo(() => {
    const out: JobExplorerFilters = {};
    for (const key of Object.keys({
      search: 0, category: 0, work_mode: 0, seniority: 0, employment_type: 0,
      analysis_status: 0, source: 0, location: 0, skill: 0, tag: 0,
      posted_after: 0, posted_before: 0,
    } satisfies Record<keyof JobExplorerFilters, 0>)) {
      const v = searchParams.get(key);
      if (v) out[key] = v;
    }
    return out;
  }, [searchParams]);

  const applied: TriState = triFromParam(searchParams, "is_applied");
  const walkin: TriState = triFromParam(searchParams, "is_walkin");
  const jd: TriState = triFromParam(searchParams, "has_jd");
  const notInterested: TriState = triFromParam(searchParams, "not_interested");
  const appliedBy: AppliedBy =
    searchParams.get("applied_by") === "user"
      ? "user"
      : searchParams.get("applied_by") === "agent"
        ? "agent"
        : "any";

  const activity: Activity =
    searchParams.get("activity") === "stale"
      ? "stale"
      : searchParams.get("activity") === "all"
        ? "all"
        : "active";

  const page = Math.max(1, Number(searchParams.get("page") ?? "1") || 1);

  const setParam = useCallback(
    (key: string, value: string | undefined, opts?: { keepPage?: boolean }) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value === undefined || value === "") next.delete(key);
          else next.set(key, value);
          if (!opts?.keepPage) next.delete("page");
          return next;
        },
        { replace: false },
      );
    },
    [setSearchParams],
  );

  const setBoolean = useCallback(
    (key: BooleanFilterKey, value: TriState) => {
      const apiKey = key === "applied" ? "is_applied" : "is_walkin";
      setParam(apiKey, paramFromTri(value));
    },
    [setParam],
  );

  const getBoolean = useCallback(
    (key: BooleanFilterKey): TriState => {
      const apiKey = key === "applied" ? "is_applied" : "is_walkin";
      return triFromParam(searchParams, apiKey);
    },
    [searchParams],
  );

  const setJd = useCallback(
    (v: TriState) => setParam("has_jd", paramFromTri(v)),
    [setParam],
  );
  const setNotInterested = useCallback(
    (v: TriState) => setParam("not_interested", paramFromTri(v)),
    [setParam],
  );
  const setAppliedBy = useCallback(
    (v: AppliedBy) => setParam("applied_by", v === "any" ? undefined : v),
    [setParam],
  );
  const setActivity = useCallback(
    (v: Activity) => setParam("activity", v === "active" ? undefined : v),
    [setParam],
  );

  const clearAll = useCallback(() => {
    setSearchParams({}, { replace: false });
  }, [setSearchParams]);

  const activeCount = useMemo(
    () =>
      Object.values(filters).filter(Boolean).length +
      BOOL_KEYS.filter((k) => getBoolean(k) !== "any").length +
      [
        jd !== "any" ? "jd" : null,
        notInterested !== "any" ? "notInterests" : null,
        appliedBy !== "any" ? "appliedBy" : null,
        activity !== "active" ? "activity" : null,
      ].filter(Boolean).length,
    [filters, getBoolean, jd, notInterested, appliedBy, activity],
  );

  /** API-facing filters for `GET /jobs`. */
  const apiFilters = useMemo(
    () => ({
      ...filters,
      is_applied: applied === "any" ? undefined : applied === "yes",
      is_walkin: walkin === "any" ? undefined : walkin === "yes",
      has_jd: jd === "yes" ? true : jd === "no" ? false : undefined,
      is_not_interested: notInterested === "yes" ? true : notInterested === "no" ? false : undefined,
      application_source: appliedBy === "user" ? "user" : appliedBy === "agent" ? "agent" : undefined,
      activity,
    }),
    [filters, applied, walkin, jd, notInterested, appliedBy, activity],
  );

  return {
    filters,
    applied,
    walkin,
    getBoolean,
    setBoolean,
    setParam,
    clearAll,
    activeCount,
    page,
    setPage: (p: number) => setParam("page", p > 1 ? String(p) : undefined, { keepPage: true }),
    apiFilters,
    jd,
    setJd,
    notInterested,
    setNotInterested,
    appliedBy,
    setAppliedBy,
    activity,
    setActivity,
  };
}

export type UseJobFilters = ReturnType<typeof useJobFilters>;
