import { Link } from "react-router-dom";

/**
 * Not-found / not-yet-implemented route state.
 * `temporary` marks routes whose screens are still being built (the router
 * is wired ahead of the pages during the build).
 */
export default function NotFoundPage({ temporary = false }: { temporary?: boolean }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-hairline bg-surface px-6 py-20 text-center">
      <p className="microcaps">{temporary ? "Coming up" : "404"}</p>
      <h1 className="mt-2 text-[20px] font-semibold text-ink">
        {temporary ? "This screen is being built" : "Page not found"}
      </h1>
      <p className="mt-1 max-w-sm text-[13px] leading-5 text-text-secondary">
        {temporary
          ? "The JobLens implementation is in progress — this route will light up as its module lands."
          : "The page you're looking for doesn't exist in this workspace."}
      </p>
      <Link
        to="/"
        className="mt-5 inline-flex h-9 items-center rounded-md border border-hairline bg-surface px-4 text-[14px] font-medium text-ink transition-colors hover:bg-canvas"
      >
        Back to workspace
      </Link>
    </div>
  );
}
