import { useQuery } from "@tanstack/react-query";
import { listJobs } from "../../lib/api/jobs";
import type { Job } from "../../types/job";

/**
 * Client-side aggregations for the Overview (documented allowed derivation,
 * design/screens/dashboard/README.md). The backend has no aggregate
 * endpoints beyond stats, so charts/counts are computed from list payloads:
 * successive `GET /jobs?page_size=100` pages cover the whole dataset
 * (currently 131 jobs — 2 pages). Query cached per-range.
 */

async function fetchAllJobs(pagesOf: number, maxPages = 6): Promise<Job[]> {
  const first = await listJobs({ page: 1, page_size: pagesOf });
  const all = [...first.items];
  const pages = Math.min(first.pages, maxPages);
  for (let p = 2; p <= pages; p++) {
    const next = await listJobs({ page: p, page_size: pagesOf });
    all.push(...next.items);
  }
  return all;
}

export function useAllJobs(enabled = true) {
  return useQuery({
    queryKey: ["jobs", "all-for-aggregates"],
    queryFn: () => fetchAllJobs(100),
    enabled,
    staleTime: 25_000,
    refetchInterval: 30_000,
  });
}

export interface ChartBin {
  label: string;
  date: string; // YYYY-MM-DD
  count: number;
}

const DAY = 86_400_000;

export function binJobsByDay(jobs: Job[], rangeDays: 7 | 30 | 90): {
  bins: ChartBin[];
  avgPerDay: number;
} {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (rangeDays - 1));
  const counts = new Map<string, number>();
  for (const job of jobs) {
    const ts = job.discovered_at ?? job.posted_at;
    if (!ts) continue;
    const d = new Date(ts);
    if (Number.isNaN(d.getTime())) continue;
    if (d.getTime() < start.getTime()) continue;
    const key = d.toISOString().slice(0, 10);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  const bins: ChartBin[] = [];
  for (let i = 0; i < rangeDays; i++) {
    const day = new Date(start.getTime() + i * DAY);
    const key = day.toISOString().slice(0, 10);
    bins.push({
      label: day.toLocaleDateString(undefined, { month: "short", day: "numeric" }),
      date: key,
      count: counts.get(key) ?? 0,
    });
  }
  const total = bins.reduce((acc, b) => acc + b.count, 0);
  return { bins, avgPerDay: rangeDays > 0 ? Math.round((total / rangeDays) * 10) / 10 : 0 };
}

export interface SkillCount {
  name: string;
  count: number;
}

export function countBy<T>(items: T[], keyOf: (t: T) => string[] | null): SkillCount[] {
  const map = new Map<string, number>();
  for (const item of items) {
    const arr = keyOf(item);
    if (!arr) continue;
    for (const raw of arr) {
      const name = raw.trim();
      if (!name) continue;
      map.set(name, (map.get(name) ?? 0) + 1);
    }
  }
  return Array.from(map.entries())
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count);
}
