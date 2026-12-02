import { useEffect, useState } from "react";

/** Tailwind-aligned breakpoints (design/design-system/responsive.md). */
export type ViewportKey = "mobile" | "tablet" | "desktop";

function subscribe(breakpointPx: number, setter: (v: boolean) => void) {
  const mq = window.matchMedia(`(min-width: ${breakpointPx}px)`);
  setter(mq.matches);
  mq.addEventListener("change", (e) => setter(e.matches));
  return () => mq.removeEventListener("change", (e) => setter(e.matches));
}

export function useMediaQuery(breakpointPx: number): boolean {
  const [matches, setMatches] = useState(false);
  useEffect(() => subscribe(breakpointPx, setMatches), [breakpointPx]);
  return matches;
}

export function useViewport(): ViewportKey {
  const isTablet = useMediaQuery(768);
  const isDesktop = useMediaQuery(1024);
  return isDesktop ? "desktop" : isTablet ? "tablet" : "mobile";
}
