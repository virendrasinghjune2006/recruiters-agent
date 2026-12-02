import type { ReactNode } from "react";

/** Keyboard-first tooltip; shown on hover/focus. Pure CSS reveal, restrained. */
export function Tooltip({
  label,
  children,
  side = "right",
}: {
  label: string;
  children: ReactNode;
  side?: "right" | "bottom";
}) {
  const pos =
    side === "right"
      ? "left-full top-1/2 ml-2 -translate-y-1/2"
      : "top-full left-1/2 mt-2 -translate-x-1/2";
  return (
    <span className="group/tip relative inline-flex">
      {children}
      <span
        role="tooltip"
        className={`pointer-events-none absolute ${pos} z-[var(--z-popover)] hidden whitespace-nowrap rounded-md border border-hairline bg-surface px-2 py-1 text-[12px] font-medium text-ink shadow-popover group-hover/tip:block group-focus-within/tip:block`}
      >
        {label}
      </span>
    </span>
  );
}
