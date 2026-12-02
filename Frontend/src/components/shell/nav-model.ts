import {
  Activity,
  Briefcase,
  LayoutDashboard,
  Plug,
  Radar,
  ScrollText,
  Settings,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
  /** Ends-with matching for parent routes (e.g. /jobs matches /jobs/:id). */
  end?: boolean;
  countKey?: "jobs";
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

/**
 * Sidebar/drawer/navigation model (design-system/components.md — Shell).
 * "Tags" lives inside the Skills page as a tab, so its nav entry routes to
 * /skills?view=tags per the approved route mapping.
 */
export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { label: "Overview", to: "/", icon: LayoutDashboard, end: true },
      { label: "Jobs", to: "/jobs", icon: Briefcase, countKey: "jobs" },
      { label: "Analysis", to: "/analysis", icon: Activity },
      { label: "Skills & Tags", to: "/skills", icon: Sparkles },
    ],
  },
  {
    label: "Operations",
    items: [
      { label: "Scraper Runs", to: "/runs", icon: Radar },
      { label: "Logs", to: "/logs", icon: ScrollText },
    ],
  },
  {
    label: "System",
    items: [
      { label: "MCP Servers", to: "/mcp", icon: Plug },
      { label: "Settings", to: "/settings", icon: Settings },
    ],
  },
];
