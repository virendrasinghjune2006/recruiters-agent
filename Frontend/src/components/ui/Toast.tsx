import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { CheckCircle2, AlertTriangle } from "lucide-react";

interface ToastItem {
  id: number;
  message: string;
  tone: "success" | "error";
}

const ToastContext = createContext<{
  toast: (message: string, tone?: ToastItem["tone"]) => void;
} | null>(null);

/** Designed toast: white surface, border, soft shadow, auto-dismiss bar. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const toast = useCallback((message: string, tone: ToastItem["tone"] = "success") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const value = useMemo(() => ({ toast }), [toast]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div aria-live="polite" className="fixed bottom-4 right-4 z-[var(--z-toast)] flex flex-col gap-2 md:bottom-6 md:right-6">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="animate-toast pointer-events-auto flex min-w-[260px] max-w-sm items-center gap-2.5 rounded-md border border-hairline bg-surface px-3.5 py-3 shadow-popover"
          >
            {t.tone === "success" ? (
              <CheckCircle2 size={16} className="shrink-0 text-success" aria-hidden="true" />
            ) : (
              <AlertTriangle size={16} className="shrink-0 text-failed" aria-hidden="true" />
            )}
            <p className="text-[13px] leading-5 text-ink">{t.message}</p>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within ToastProvider");
  return ctx.toast;
}
