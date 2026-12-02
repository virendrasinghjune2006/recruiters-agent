import { useEffect, useRef, useState } from "react";
import { useJobStats, useWorkerRuns } from "../../hooks/queries";
import type { WorkerRun } from "../../types/worker";

/**
 * Notification center backend = derived live state (task §30). The backend
 * has no notification API — items are generated from transitions the app
 * already observes (run status changes, dataset growth). Local memory only,
 * resets on reload; documented limitation.
 */

export interface NotificationItem {
  id: string;
  title: string;
  body: string;
  ts: string | null;
}

const MAX_ITEMS = 20;

function snapshotRuns(runs: WorkerRun[]): Map<number, WorkerRun["status"]> {
  return new Map(runs.map((r) => [r.id, r.status]));
}

export function useDerivedNotifications() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [read, setRead] = useState<Set<string>>(new Set());
  const [open, setOpen] = useState(false);

  const { data: runsData } = useWorkerRuns(true);
  const { data: stats } = useJobStats(true);

  const prevStatuses = useRef<Map<number, WorkerRun["status"]> | null>(null);
  const prevTotal = useRef<number | null>(null);

  useEffect(() => {
    const runs = runsData?.items;
    if (!runs) return;

    const now = new Date().toISOString();
    const statuses = snapshotRuns(runs);
    const fresh: NotificationItem[] = [];

    if (prevStatuses.current) {
      for (const run of runs) {
        const prev = prevStatuses.current.get(run.id);
        if (prev && prev === "running" && run.status === "completed") {
          fresh.push({
            id: `run-${run.id}-completed`,
            title: `Scrape run #${run.id} completed`,
            body: `${run.jobs_created} new · ${run.jobs_found} found · ${run.emails_processed} emails processed`,
            ts: run.finished_at ?? now,
          });
        } else if (prev && prev === "running" && run.status === "failed") {
          fresh.push({
            id: `run-${run.id}-failed`,
            title: `Scrape run #${run.id} failed`,
            body: run.error_message ?? "No error detail provided",
            ts: run.finished_at ?? now,
          });
        }
      }
    }

    if (prevTotal.current !== null && stats && stats.total > prevTotal.current) {
      fresh.push({
        id: `jobs-${now}`,
        title: "New jobs in your pipeline",
        body: `${stats.total - prevTotal.current} jobs were added to the workspace`,
        ts: now,
      });
    }

    prevStatuses.current = statuses;
    if (stats) prevTotal.current = stats.total;

    if (fresh.length > 0) {
      setItems((prev) => [...fresh, ...prev].slice(0, MAX_ITEMS));
    }
  }, [runsData, stats]);

  const unreadCount = items.filter((n) => !read.has(n.id)).length;
  const markAllRead = () => setRead(new Set(items.map((n) => n.id)));

  return { items, unreadCount, markAllRead, open, setOpen };
}
