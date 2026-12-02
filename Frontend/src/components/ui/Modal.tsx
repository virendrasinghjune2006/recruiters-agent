import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[var(--z-drawer)]" role="dialog" aria-modal="true" aria-label={title}>
      <button
        aria-label="Close dialog"
        tabIndex={-1}
        className="absolute inset-0 bg-scrim animate-fade cursor-default"
        onClick={onClose}
      />
      <div className="absolute inset-0 flex items-start justify-center pt-[15vh] px-4">
        <div
          ref={ref}
          className="w-full max-w-md rounded-lg border border-hairline bg-surface shadow-overlay animate-overlay"
        >
          <div className="flex items-center justify-between border-b border-hairline px-5 py-3.5">
            <h2 className="text-[15px] font-semibold text-ink">{title}</h2>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="rounded-md p-1.5 text-text-secondary hover:bg-surface-alt hover:text-ink"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
          <div className="px-5 py-4 text-[14px] leading-[22px] text-text-secondary">{children}</div>
          {footer ? (
            <div className="flex justify-end gap-2 border-t border-hairline px-5 py-3">{footer}</div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
