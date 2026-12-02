import { Bell } from "lucide-react";
import { useEffect, useRef } from "react";
import { useDerivedNotifications } from "./notification-logic";
import { InfoStrip } from "../ui/Controls";

/** Bell + dropdown panel. Content is derived from live query transitions. */
export function NotificationCenter() {
  const { items, unreadCount, markAllRead, open, setOpen } = useDerivedNotifications();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, setOpen]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : "Notifications"}
        aria-expanded={open}
        onClick={() => {
          setOpen(!open);
          if (!open) markAllRead();
        }}
        className="relative flex h-9 w-9 items-center justify-center rounded-md text-text-secondary transition-colors duration-(--motion-fast) hover:bg-surface-alt hover:text-ink"
      >
        <Bell size={17} aria-hidden="true" />
        {unreadCount > 0 ? (
          <span
            className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-processing"
            aria-hidden="true"
          />
        ) : null}
      </button>

      {open ? (
        <div className="absolute right-0 top-full z-[var(--z-popover)] mt-2 w-80 rounded-lg border border-hairline bg-surface shadow-popover animate-overlay">
          <div className="border-b border-hairline px-4 py-3">
            <p className="text-[13px] font-semibold text-ink">Notifications</p>
          </div>
          <div className="max-h-80 overflow-y-auto">
            {items.length === 0 ? (
              <div className="px-4 py-4">
                <InfoStrip>
                  Watching your workspace — run completions and new-job events will appear here
                  while the app is open.
                </InfoStrip>
              </div>
            ) : (
              <ul>
                {items.map((n) => (
                  <li key={n.id} className="border-b border-hairline px-4 py-3 last:border-b-0">
                    <p className="text-[13px] font-medium text-ink">{n.title}</p>
                    <p className="mt-0.5 text-[12px] leading-5 text-text-secondary">{n.body}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <p className="border-t border-hairline px-4 py-2.5 text-[11px] text-text-muted">
            Local session events · backend does not persist notifications
          </p>
        </div>
      ) : null}
    </div>
  );
}
