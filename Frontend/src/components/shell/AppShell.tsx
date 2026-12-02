import { useEffect, useState, useSyncExternalStore } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { AlertCircle, RotateCcw } from "lucide-react";
import { Sidebar, NavigationDrawer } from "./Sidebar";
import { TopBar } from "./TopBar";
import { CommandPalette } from "./CommandPalette";
import { useViewport } from "../../hooks/use-media-query";
import { useJobStats } from "../../hooks/queries";
import type { NavCounts } from "./nav-counts";
import { isDisconnected, subscribeConnection } from "../../lib/connection";

const SIDEBAR_KEY = "joblens.sidebar.collapsed";

export function AppShell() {
  const viewport = useViewport();
  const desktop = viewport === "desktop";
  const disconnected = useSyncExternalStore(subscribeConnection, isDisconnected);
  const qc = useQueryClient();
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem(SIDEBAR_KEY) === "1",
  );
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const { data: stats } = useJobStats(true);
  const counts: NavCounts = { jobs: stats?.total };
  const location = useLocation();

  // Close transient UI on navigation and when crossing viewports.
  useEffect(() => {
    setDrawerOpen(false);
  }, [location.pathname]);
  useEffect(() => {
    if (desktop) setDrawerOpen(false);
  }, [desktop]);

  const toggle = () => {
    setCollapsed((c) => {
      localStorage.setItem(SIDEBAR_KEY, c ? "0" : "1");
      return !c;
    });
  };

  return (
    <div className="min-h-dvh bg-canvas">
      {/* Desktop sidebar (fixed) */}
      {desktop ? (
        <Sidebar collapsed={collapsed} onToggle={toggle} counts={counts} />
      ) : null}

      {/* Mobile/tablet drawer */}
      <NavigationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} counts={counts} />

      <div
        className={`flex min-h-dvh flex-col transition-[padding] duration-(--motion-base) ${
          desktop ? (collapsed ? "lg:pl-16" : "lg:pl-64") : ""
        }`}
      >
        <TopBar
          onOpenDrawer={() => setDrawerOpen(true)}
          onOpenPalette={() => setPaletteOpen(true)}
        />
        {disconnected ? (
          <div
            role="alert"
            className="sticky top-14 z-[calc(var(--z-header)-1)] mx-4 mb-0 mt-0 flex flex-wrap items-center gap-2.5 rounded-lg border border-failed-soft bg-failed-soft/60 px-4 py-2.5 text-[13px] text-failed md:mx-6"
          >
            <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-failed-soft">
              <AlertCircle size={13} aria-hidden="true" />
            </span>
            <span>
              Backend unreachable — showing the most recent data this session received.
            </span>
            <button
              type="button"
              onClick={() => void qc.refetchQueries()}
              className="ml-auto inline-flex items-center gap-1.5 rounded-md border border-hairline bg-surface px-3 py-1 text-[12px] font-medium text-ink transition-colors hover:bg-canvas"
            >
              <RotateCcw size={12} aria-hidden="true" /> Try again
            </button>
          </div>
        ) : null}
        <main id="main-content" className="animate-page mx-auto w-full max-w-[1280px] flex-1 px-4 py-6 md:px-6">
          <Outlet />
        </main>
        <footer className="mx-auto w-full max-w-[1280px] px-4 pb-6 text-[11px] text-text-muted md:px-6">
          JobLens · local workspace frontend for the Job Scraper API
        </footer>
      </div>

      <CommandPalette
        open={paletteOpen}
        onOpen={() => setPaletteOpen(true)}
        onClose={() => setPaletteOpen(false)}
      />
    </div>
  );
}
