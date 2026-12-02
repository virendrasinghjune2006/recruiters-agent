import { createBrowserRouter, Navigate, Outlet } from "react-router-dom";
import { AppShell } from "../components/shell/AppShell";
import DesignGatePage from "../pages/DesignGatePage";
import NotFoundPage from "../pages/NotFoundPage";
import JobsPage from "../features/jobs/JobsPage";
import JobDetailPage from "../features/jobs/JobDetailPage";
import DashboardPage from "../features/dashboard/DashboardPage";
import AnalysisPage from "../features/analysis/AnalysisPage";
import SkillsPage from "../features/skills/SkillsPage";
import RunsPage from "../features/runs/RunsPage";
import SettingsPage from "../features/settings/SettingsPage";
import McpPage from "../features/mcp/McpPage";
import LogsPage from "../features/logs/LogsPage";
import LoginPage from "../features/auth/LoginPage";
import RegisterPage from "../features/auth/RegisterPage";
import { Spinner } from "../components/ui/Skeleton";
import { useAuth } from "./AuthContext";

/**
 * Route manifest (task §15). /__design is the internal design-system gate.
 * /logs is the Operations screen (application logs + backend/terminal errors).
 *
 * Auth enforcement (plan §4): the backend rejects unauthenticated /api and
 * /mcp requests, so the frontend guard is UX only — it waits for the
 * silent refresh to finish and shows the login page when anonymous.
 */
function RequireAuth() {
  const { status } = useAuth();
  if (status === "booting") {
    return (
      <div className="flex min-h-svh items-center justify-center">
        <Spinner size={22} />
      </div>
    );
  }
  if (status === "anon") return <Navigate to="/login" replace />;
  return <Outlet />;
}

export const router = createBrowserRouter([
  {
    element: <RequireAuth />,
    children: [
      {
        path: "/",
        element: <AppShell />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: "jobs", element: <JobsPage /> },
          { path: "jobs/:id", element: <JobDetailPage /> },
          { path: "analysis", element: <AnalysisPage /> },
          { path: "logs", element: <LogsPage /> },
          { path: "skills", element: <SkillsPage /> },
          { path: "runs", element: <RunsPage /> },
          { path: "settings", element: <SettingsPage /> },
          { path: "mcp", element: <McpPage /> },
        ],
      },
    ],
  },
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "__design", element: <DesignGatePage /> },
  { path: "*", element: <NotFoundPage /> },
]);
