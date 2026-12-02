import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

/**
 * Drawer with scrim; variant "right" = desktop filter panel, variant
 * "sheet" = mobile bottom sheet (full-height-ish with grab handle).
 */
export function Drawer({
  open,
  onClose,
  title,
  children,
  footer,
  variant = "right",
  labelledBy,
}: {
  open: boolean;
  onClose: () => void;
  title?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  variant?: "right" | "sheet";
  labelledBy?: string;
}) {
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const isSheet = variant === "sheet";
  return (
    <div className="fixed inset-0 z-[var(--z-drawer)]" role="dialog" aria-modal="true" aria-labelledby={labelledBy}>
      <button
        aria-label="Close overlay"
        className="absolute inset-0 bg-scrim animate-fade cursor-default"
        onClick={onClose}
        tabIndex={-1}
      />
      <div
        ref={panelRef}
        className={`absolute bg-surface border-hairline flex flex-col overflow-hidden animate-overlay ${
          isSheet
            ? "inset-x-0 bottom-0 top-[10%] rounded-t-xl border-t"
            : "right-0 top-0 h-full w-[min(360px,90vw)] border-l"
        }`}
      >
        {isSheet ? (
          <div className="mx-auto mt-2 h-1 w-9 shrink-0 rounded-full bg-hairline" aria-hidden="true" />
        ) : null}
        {title ? (
          <div className="flex items-center justify-between px-5 py-4">
            <h2 className="text-[15px] font-semibold text-ink">{title}</h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close panel"
              className="rounded-md p-1.5 text-text-secondary transition-colors hover:bg-surface-alt hover:text-ink"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        ) : null}
        <div className="flex-1 overflow-y-auto px-5 py-2">{children}</div>
        {footer ? (
          <div className="border-t border-hairline px-5 py-3">{footer}</div>
        ) : null}
      </div>
    </div>
  );
}
