import { ChevronLeft, ChevronRight } from "lucide-react";

interface PageWindow {
  page: number;
  pages: number;
  total: number;
  page_size: number;
}

function windowPages(current: number, total: number): (number | "gap")[] {
  const out: (number | "gap")[] = [];
  const push = (v: number | "gap") => out.push(v);
  if (total <= 7) {
    for (let i = 1; i <= total; i++) push(i);
    return out;
  }
  push(1);
  if (current > 3) push("gap");
  for (let i = Math.max(2, current - 1); i <= Math.min(total - 1, current + 1); i++) push(i);
  if (current < total - 2) push("gap");
  push(total);
  return out;
}

/** Pagination — numbers with gaps, First/Last, prev/next, range summary. */
export function Pagination({
  data,
  onPage,
  PrevIcon = ChevronLeft,
  NextIcon = ChevronRight,
}: {
  data: PageWindow;
  onPage: (page: number) => void;
  PrevIcon?: typeof ChevronLeft;
  NextIcon?: typeof ChevronRight;
}) {
  const { page, pages, total } = data;
  if (pages <= 0 || total === 0) return null;

  const first = (page - 1) * data.page_size + 1;
  const last = Math.min(page * data.page_size, total);
  const clamped = Math.min(Math.max(1, page), Math.max(1, pages));

  const btn =
    "inline-flex h-8 items-center justify-center rounded-md border border-hairline bg-surface text-[13px] font-medium text-text-secondary transition-colors duration-(--motion-fast) hover:border-hairline-strong hover:text-ink disabled:cursor-not-allowed disabled:opacity-40";

  return (
    <nav
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-hairline bg-surface px-4 py-3"
      aria-label="Pagination"
    >
      <p className="text-[12px] tabular-nums text-text-secondary">
        {total > 0 ? (
          <>
            Showing <span className="font-medium text-ink">{first}–{last}</span> of{" "}
            <span className="font-medium text-ink">{total}</span>
          </>
        ) : (
          "No results"
        )}
      </p>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          className={`${btn} px-2`}
          aria-label="Previous page"
          disabled={clamped <= 1}
          onClick={() => onPage(clamped - 1)}
        >
          <PrevIcon size={14} aria-hidden="true" />
        </button>
        {windowPages(clamped, pages).map((p, i) =>
          p === "gap" ? (
            <span key={`gap-${i}`} className="px-1 text-[12px] text-text-muted" aria-hidden="true">
              …
            </span>
          ) : (
            <button
              key={p}
              type="button"
              aria-label={`Page ${p}`}
              aria-current={p === clamped ? "page" : undefined}
              onClick={() => onPage(p)}
              className={`${btn} min-w-8 px-2 tabular-nums ${
                p === clamped
                  ? "!border-brand !bg-brand text-white !text-white hover:!text-white"
                  : ""
              }`}
            >
              {p}
            </button>
          ),
        )}
        <button
          type="button"
          className={`${btn} px-2`}
          aria-label="Next page"
          disabled={clamped >= pages}
          onClick={() => onPage(clamped + 1)}
        >
          <NextIcon size={14} aria-hidden="true" />
        </button>
      </div>
    </nav>
  );
}
