import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  Search,
  CornerDownLeft,
  ArrowUpDown,
  Briefcase,
  Compass,
  Zap,
} from "lucide-react";
import { useCmdK } from "../../hooks/use-cmd-k";
import { useJobs } from "../../hooks/queries";
import { NAV_GROUPS } from "./nav-model";
import { StatusBadge } from "../ui/StatusBadge";

interface PaletteAction {
  id: string;
  label: string;
  hint?: string;
  run: () => void;
}

const ESCAPE_HINT = "esc close";

/**
 * Command palette (§29): ⌘/Ctrl+K or top-bar button. Groups: NAVIGATE,
 * ACTIONS, JOBS (live `GET /jobs?search=`). Keyboard: ↑↓ move, ↵ select,
 * esc close. Focus is captured to the input while open.
 */
export function CommandPalette({
  open,
  onOpen,
  onClose,
}: {
  open: boolean;
  onOpen: () => void;
  onClose: () => void;
}) {
  useCmdK(onOpen, true);
  // Escape closes even when typing in inputs.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return <PaletteBody onClose={onClose} />;
}

function PaletteBody({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const trimmed = query.trim().toLowerCase();

  const jobSearchTerm = useMemo(
    () => (query.trim().length >= 2 ? query.trim() : ""),
    [query],
  );
  const jobsQuery = useJobs(
    useMemo(() => ({ search: jobSearchTerm || undefined, page_size: 5 }), [jobSearchTerm]),
    false,
  );
  const jobs = useMemo(
    () => (jobSearchTerm ? (jobsQuery.data?.items ?? []) : []),
    [jobSearchTerm, jobsQuery.data],
  );

  const navigateActions: PaletteAction[] = useMemo(
    () =>
      NAV_GROUPS.flatMap((g) => g.items).map((item) => ({
        id: `nav-${item.to}`,
        label: `Go to ${item.label}`,
        run: () => navigate(item.to),
      })),
    [navigate],
  );

  const quickActions: PaletteAction[] = useMemo(
    () => [
      {
        id: "action-refresh",
        label: "Refresh data",
        hint: "Re-sync all operational queries",
        run: () => {
          void qc.refetchQueries({ predicate: () => true });
        },
      },
      {
        id: "action-jobs",
        label: "Browse all jobs",
        hint: "Open the Job Explorer",
        run: () => navigate("/jobs"),
      },
    ],
    [qc, navigate],
  );

  const filteredNav = navigateActions.filter((a) =>
    trimmed ? a.label.toLowerCase().includes(trimmed) : true,
  );
  const filteredActions = quickActions.filter((a) =>
    trimmed ? a.label.toLowerCase().includes(trimmed) : true,
  );

  type Row =
    | { kind: "group-label"; label: string }
    | { kind: "hint"; label: string }
    | { kind: "action"; action: PaletteAction; icon: React.ReactNode }
    | { kind: "job"; id: number; title: string; company: string | null; status: string };

  const rows: Row[] = useMemo(() => {
    const out: Row[] = [];
    if (filteredNav.length > 0) {
      out.push({ kind: "group-label", label: "NAVIGATE" });
      filteredNav.forEach((a) =>
        out.push({ kind: "action", action: a, icon: <Compass size={15} aria-hidden="true" /> }),
      );
    }
    if (filteredActions.length > 0) {
      out.push({ kind: "group-label", label: "ACTIONS" });
      filteredActions.forEach((a) =>
        out.push({ kind: "action", action: a, icon: <Zap size={15} aria-hidden="true" /> }),
      );
    }
    if (jobSearchTerm) {
      out.push({ kind: "group-label", label: "JOBS" });
      if (jobsQuery.isPending) {
        out.push({ kind: "hint", label: "Searching…" });
      } else if (jobs.length === 0) {
        out.push({ kind: "hint", label: "No jobs matched this search" });
      } else {
        jobs.forEach((j) =>
          out.push({
            kind: "job",
            id: j.id,
            title: j.title ?? "Untitled role",
            company: j.company,
            status: j.analysis_status,
          }),
        );
      }
    }
    return out;
  }, [filteredNav, filteredActions, jobSearchTerm, jobsQuery.data, jobsQuery.isPending]);

  const selectableRows = rows.filter(
    (r): r is Extract<Row, { kind: "action" | "job" }> => r.kind !== "group-label",
  );

  useEffect(() => {
    setActive(0);
  }, [query]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const choose = (row: Extract<Row, { kind: "action" | "job" }>) => {
    onClose();
    if (row.kind === "action") row.action.run();
    else navigate(`/jobs/${row.id}`);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => Math.min(a + 1, selectableRows.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const row = selectableRows[active];
      if (row) choose(row);
    } else if (e.key === "Escape") {
      onClose();
    }
  };

  // Map flat selectable index → DOM row for scrollIntoView + aria.
  let selectableIndex = -1;

  return (
    <div
      className="fixed inset-0 z-[var(--z-popover)]"
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
      onKeyDown={onKeyDown}
    >
      <button
        aria-label="Close command palette"
        tabIndex={-1}
        className="absolute inset-0 bg-scrim animate-fade cursor-default"
        onClick={onClose}
      />
      <div className="absolute inset-x-4 top-[12vh] mx-auto max-w-[640px] animate-overlay rounded-lg border border-hairline bg-surface shadow-overlay">
        <div className="flex items-center gap-2.5 border-b border-hairline px-4">
          <Search size={16} className="shrink-0 text-text-muted" aria-hidden="true" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search jobs, skills, or type a command…"
            aria-label="Search commands"
            className="h-12 w-full bg-transparent text-[15px] text-ink outline-none placeholder:text-text-muted"
          />
        </div>

        <div ref={listRef} className="max-h-[52vh] overflow-y-auto p-2" role="listbox">
          {rows.map((row, i) => {
            if (row.kind === "group-label") {
              return (
                <p key={`label-${i}`} className="microcaps px-2.5 pb-1 pt-3 first:pt-1">
                  {row.label}
                </p>
              );
            }
            if (row.kind === "hint") {
              return (
                <p key={`hint-${i}`} className="px-2.5 py-2 text-[12px] text-text-muted">
                  {row.label}
                </p>
              );
            }
            selectableIndex += 1;
            const isActiveRow = selectableIndex === active;
            if (row.kind === "action") {
              return (
                <button
                  key={row.action.id}
                  type="button"
                  role="option"
                  aria-selected={isActiveRow}
                  onClick={() => choose(row)}
                  onMouseMove={() => setActive(selectableIndex)}
                  className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2.5 text-left text-[13px] transition-colors duration-(--motion-fast) ${
                    isActiveRow ? "bg-surface-alt text-ink" : "text-text-secondary"
                  }`}
                >
                  {row.icon}
                  <span className="flex-1 font-medium">{row.action.label}</span>
                  {row.action.hint ? (
                    <span className="text-[11px] text-text-muted">{row.action.hint}</span>
                  ) : null}
                  {isActiveRow ? (
                    <CornerDownLeft size={13} className="text-text-muted" aria-hidden="true" />
                  ) : null}
                </button>
              );
            }
            return (
              <button
                key={`job-${row.id}`}
                type="button"
                role="option"
                aria-selected={isActiveRow}
                onClick={() => choose(row)}
                onMouseMove={() => setActive(selectableIndex)}
                className={`flex w-full items-center gap-2.5 rounded-md px-2.5 py-2.5 text-left transition-colors duration-(--motion-fast) ${
                  isActiveRow ? "bg-surface-alt" : ""
                }`}
              >
                <Briefcase size={15} className="shrink-0 text-text-muted" aria-hidden="true" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-medium text-ink">
                    {row.title}
                  </span>
                  <span className="block truncate text-[11px] text-text-muted">
                    {row.company ?? "—"}
                  </span>
                </span>
                <StatusBadge status={row.status as never} size="sm" />
                {isActiveRow ? (
                  <CornerDownLeft size={13} className="text-text-muted" aria-hidden="true" />
                ) : null}
              </button>
            );
          })}
          {rows.length === 0 ? (
            <p className="px-2.5 py-6 text-center text-[13px] text-text-muted">
              Nothing matched — try a job title or a route name.
            </p>
          ) : null}
        </div>

        <div className="flex items-center gap-4 border-t border-hairline px-4 py-2.5 text-[11px] text-text-muted">
          <span className="inline-flex items-center gap-1">
            <ArrowUpDown size={11} aria-hidden="true" /> navigate
          </span>
          <span className="inline-flex items-center gap-1">
            <CornerDownLeft size={11} aria-hidden="true" /> select
          </span>
          <span className="ml-auto">{ESCAPE_HINT}</span>
        </div>
      </div>
    </div>
  );
}
