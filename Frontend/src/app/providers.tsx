import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { ToastProvider } from "../components/ui/Toast";
import { setDisconnected } from "../lib/connection";

const queryCache = new QueryCache();

const queryClient = new QueryClient({
  queryCache,
  defaultOptions: {
    queries: {
      // Operational screens poll; default stale window tuned to that cadence.
      staleTime: 10_000,
      retry: (failureCount, error) => {
        // 4xx are permanent (validation/not-found) — don't retry.
        if (error instanceof Error && "status" in error) {
          const status = (error as { status?: number }).status;
          if (status !== undefined && status < 500) return false;
        }
        return failureCount < 2;
      },
      refetchOnWindowFocus: true,
    },
    mutations: { retry: false },
  },
});

/**
 * Connectivity watch: any query whose last fetch failed at the network level
 * (or 5xx) marks the app disconnected → AppShell shows a stale-data banner.
 * Any successful data fetch clears it. 4xx errors are ignored (resource-level).
 */
queryCache.subscribe((event) => {
  if (event.type !== "updated") return;
  const { error, data } = event.query.state;
  if (error) {
    const status = (error as { status?: number }).status;
    if (status === undefined || status >= 500) setDisconnected(true);
  } else if (data !== undefined) {
    setDisconnected(false);
  }
});

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>{children}</ToastProvider>
    </QueryClientProvider>
  );
}
