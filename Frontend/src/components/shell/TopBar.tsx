import { Link, useLocation } from "react-router-dom";
import { Command, Menu } from "lucide-react";
import { NotificationCenter } from "./NotificationCenter";

/** Breadcrumb segments derived from the current path (design: "Workspace / …"). */
function useBreadcrumb(): string {
  const { pathname } = useLocation();
  const segments = pathname
    .split("/")
    .filter(Boolean)
    .map((s) => (/^\d+$/.test(s) ? "Job detail" : s.charAt(0).toUpperCase() + s.slice(1)));
  if (segments.length === 0) return "Overview";
  return segments.join(" / ");
}

export function TopBar({
  onOpenDrawer,
  onOpenPalette,
}: {
  onOpenDrawer: () => void;
  onOpenPalette: () => void;
}) {
  const breadcrumb = useBreadcrumb();
  return (
    <header className="sticky top-0 z-[var(--z-header)] flex h-14 items-center gap-3 border-b border-hairline bg-surface px-4 md:px-6">
      {/* Mobile: hamburger + brand */}
      <button
        type="button"
        onClick={onOpenDrawer}
        aria-label="Open navigation"
        className="flex h-9 w-9 items-center justify-center rounded-md text-text-secondary transition-colors hover:bg-surface-alt hover:text-ink lg:hidden"
      >
        <Menu size={18} aria-hidden="true" />
      </button>
      <Link to="/" className="text-[14px] font-semibold text-ink lg:hidden">
        JobLens
      </Link>

      {/* Desktop: breadcrumb + search affordance */}
      <div className="hidden min-w-0 flex-1 items-center gap-3 lg:flex">
        <p className="shrink-0 text-[13px] text-text-secondary">
          <span className="font-medium text-ink">Workspace</span>
          <span aria-hidden="true" className="mx-1.5 text-text-muted">
            /
          </span>
          <span>{breadcrumb}</span>
        </p>
        <button
          type="button"
          onClick={onOpenPalette}
          aria-label="Open command palette"
          className="ml-2 flex h-9 w-full max-w-md items-center gap-2 rounded-md border border-hairline bg-canvas px-3 text-[13px] text-text-muted transition-colors duration-(--motion-fast) hover:border-hairline-strong hover:text-text-secondary"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" strokeLinecap="round" />
          </svg>
          <span className="flex-1 text-left">Search jobs, skills, actions…</span>
          <kbd className="rounded border border-hairline bg-surface px-1.5 py-0.5 text-[11px] font-medium text-text-muted">
            ⌘K
          </kbd>
        </button>
      </div>

      <div className="ml-auto flex items-center gap-1.5">
        <button
          type="button"
          onClick={onOpenPalette}
          aria-label="Open command palette"
          className="hidden items-center gap-1.5 rounded-md border border-hairline bg-surface px-2.5 py-1.5 text-[12px] font-medium text-text-secondary transition-colors hover:border-hairline-strong hover:text-ink md:flex lg:hidden"
        >
          <Command size={14} aria-hidden="true" />
          K
        </button>
        <NotificationCenter />
      </div>
    </header>
  );
}
