import { NavLink } from "react-router-dom";
import { PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import { NAV_GROUPS } from "./nav-model";
import type { NavItem } from "./nav-model";
import { Wordmark } from "../domain/Wordmark";
import { brand } from "../../config/brand";
import { Tooltip } from "../ui/Tooltip";
import type { NavCounts } from "./nav-counts";

function SidebarItem({
  item,
  collapsed,
  count,
  onNavigate,
}: {
  item: NavItem;
  collapsed: boolean;
  count?: number;
  onNavigate?: () => void;
}) {
  const left = (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        `group relative flex h-10 items-center rounded-md text-[14px] font-medium transition-colors duration-(--motion-fast) ${
          collapsed
            ? "h-10 w-10 justify-center px-0"
            : "gap-2.5 px-2.5"
        } ${
          isActive
            ? "before:absolute before:inset-y-1 before:left-0 before:w-0.5 before:rounded-full before:bg-brand bg-surface-alt text-brand-hover"
            : "text-text-secondary hover:bg-surface-alt hover:text-ink"
        }`
      }
    >
      <item.icon size={20} className="shrink-0" aria-hidden="true" />
      {collapsed ? null : (
        <>
          <span className="truncate">{item.label}</span>
          {item.countKey && count !== undefined ? (
            <span className="ml-auto rounded-full bg-canvas px-1.5 py-0.5 text-[11px] font-medium text-text-muted tabular-nums">
              {count}
            </span>
          ) : null}
        </>
      )}
    </NavLink>
  );

  if (!collapsed) return left;
  return (
    <Tooltip label={item.label}>
      <span className="flex w-full">{left}</span>
    </Tooltip>
  );
}

/** Desktop sidebar — white surface, 1px right hairline, 256px ↔ 64px. */
export function Sidebar({
  collapsed,
  onToggle,
  counts,
}: {
  collapsed: boolean;
  onToggle: () => void;
  counts: NavCounts;
}) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-[var(--z-header)] flex flex-col border-r border-hairline bg-surface transition-[width] duration-(--motion-base) ${
        collapsed ? "w-16" : "w-64"
      }`}
      aria-label="Workspace navigation"
    >
      <div
        className={`flex h-14 shrink-0 items-center border-b border-hairline ${
          collapsed ? "justify-center px-0" : "justify-between px-4"
        }`}
      >
        <Wordmark collapsed={collapsed} />
        {!collapsed ? (
          <button
            type="button"
            onClick={onToggle}
            aria-label="Collapse sidebar"
            className="rounded-md p-1.5 text-text-muted transition-colors hover:bg-surface-alt hover:text-ink"
          >
            <PanelLeftClose size={16} aria-hidden="true" />
          </button>
        ) : null}
      </div>

      <nav className="flex-1 overflow-y-auto px-1 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="mb-5 last:mb-0">
            {collapsed ? (
              <div className="mx-auto mb-2 h-px w-6 bg-hairline" aria-hidden="true" />
            ) : (
              <p className="microcaps px-2.5 mb-1.5">{group.label}</p>
            )}
            <div className="space-y-0.5">
              {group.items.map((item) => (
                <SidebarItem
                  key={item.to}
                  item={item}
                  collapsed={collapsed}
                  count={item.countKey ? counts[item.countKey] : undefined}
                />
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="shrink-0 border-t border-hairline p-3">
        {collapsed ? (
          <div className="flex flex-col items-center gap-2">
            <span
              aria-hidden="true"
              className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-accent-soft text-[12px] font-semibold text-brand-hover"
            >
              JL
            </span>
            <button
              type="button"
              onClick={onToggle}
              aria-label="Expand sidebar"
              className="rounded-md p-1.5 text-text-muted transition-colors hover:bg-surface-alt hover:text-ink"
            >
              <PanelLeftOpen size={16} aria-hidden="true" />
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-accent-soft text-[12px] font-semibold text-brand-hover"
            >
              JL
            </span>
            <div className="min-w-0">
              <p className="truncate text-[13px] font-medium text-ink">My pipeline</p>
              <p className="truncate text-[11px] text-text-muted">
                {brand.workspace} · {brand.version}
              </p>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}

/** Mobile slide-in drawer — same nav model, scrim, Esc/backdrop close. */
export function NavigationDrawer({
  open,
  onClose,
  counts,
}: {
  open: boolean;
  onClose: () => void;
  counts: NavCounts;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[var(--z-drawer)]" role="dialog" aria-modal="true" aria-label="Workspace navigation">
      <button
        aria-label="Close navigation"
        tabIndex={-1}
        className="absolute inset-0 bg-scrim animate-fade cursor-default"
        onClick={onClose}
      />
      <div className="absolute inset-y-0 left-0 flex w-[84%] max-w-80 flex-col border-r border-hairline bg-surface animate-overlay">
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-hairline px-4">
          <Wordmark />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="rounded-md p-1.5 text-text-secondary transition-colors hover:bg-surface-alt hover:text-ink"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto px-2 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label} className="mb-5 last:mb-0">
              <p className="microcaps px-2.5 mb-1.5">{group.label}</p>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <SidebarItem
                    key={item.to}
                    item={item}
                    collapsed={false}
                    count={item.countKey ? counts[item.countKey] : undefined}
                    onNavigate={onClose}
                  />
                ))}
              </div>
            </div>
          ))}
        </nav>
        <div className="flex items-center gap-2.5 border-t border-hairline p-3">
          <span
            aria-hidden="true"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-accent-soft text-[12px] font-semibold text-brand-hover"
          >
            JL
          </span>
          <p className="truncate text-[13px] font-medium text-ink">{brand.workspace}</p>
        </div>
      </div>
    </div>
  );
}
