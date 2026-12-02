import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Command, RefreshCw } from "lucide-react";
import { PageHeader } from "../../components/domain/PageHeader";
import { Card as SettingsCard } from "./SettingsCard";
import { Switch } from "../../components/ui/Controls";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { Input, Select } from "../../components/ui/Input";
import { InfoStrip } from "../../components/ui/Controls";
import { Modal } from "../../components/ui/Modal";
import { API_BASE_URL } from "../../config/api";
import { brand } from "../../config/brand";
import { AccountCard } from "./AccountCard";
import { InvitesCard } from "./InvitesCard";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";
import { EmptyState } from "../../components/domain/States";
import { usePreferences, useUpdatePreferencesMutation, usePruneOldJobsMutation } from "../../hooks/queries";
import { useResumes, useCreateResumeMutation, useUpdateResumeMutation, useDeleteResumeMutation, useSyncResumeMutation, useDriveStatus, useConnectDriveMutation, useExchangeDriveTokenMutation, useDisconnectDriveMutation } from "../../hooks/queries";
import { useToast } from "../../components/ui/Toast";
import type { ApiError } from "../../lib/api/http";
import { copyText } from "../../lib/copy";

/**
 * Settings — runtime workspace configuration (plan v2).
 *
 * Every setting below maps to a backend contract field: the user
 * preferences contract (GET/PUT /api/auth/preferences) and the resume
 * / Drive surface (Backend/resumes). Env-derived defaults remain the
 * backend fallback until a user saves values here.
 */

const NOTIFICATION_KEYS = [
  ["run-completed", "Scraper run completed"],
  ["run-failed", "Scraper run failed"],
  ["analysis-completed", "Analysis completed"],
  ["analysis-failed", "Analysis failed"],
] as const;

export default function SettingsPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const prefsQuery = usePreferences();
  const updatePrefs = useUpdatePreferencesMutation();

  const prefs = prefsQuery.data?.preferences;

  const [density, setDensity] = useState<"standard" | "compact">("standard");
  const [motion, setMotion] = useState(true);
  const [notify, setNotify] = useState<Record<string, boolean>>({});
  const [gmailEmail, setGmailEmail] = useState("");
  const [gmailPassword, setGmailPassword] = useState("");

  useEffect(() => {
    setGmailEmail(prefs?.gmail_email ?? "");
    setGmailPassword(prefs?.gmail_password ?? "");
  }, [prefs?.gmail_email, prefs?.gmail_password]);

  const saveGmail = () => {
    updatePrefs.mutate(
      { gmail_email: gmailEmail.trim() || undefined, gmail_password: gmailPassword },
      {
        onSuccess: () => toast("Gmail settings saved"),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  const saveMailDelete = (value: boolean) => {
    updatePrefs.mutate({ mail_delete_after_extract: value }, {
      onSuccess: () => toast(value ? "Job mails will be deleted after extraction" : "Job mails kept after extraction"),
      onError: (e) => toast((e as ApiError).message, "error"),
    });
  };

  const saveAnalyzerPrefs = () => {
    const retries = Number(localRetries);
    const batch = Number(localBatchSize);
    updatePrefs.mutate(
      {
        jd_analysis_retries: Number.isFinite(retries) ? retries : undefined,
        jd_analysis_batch_size: Number.isFinite(batch) ? batch : undefined,
      },
      {
        onSuccess: () => toast("JD analyzer preferences saved"),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  const [localRetries, setLocalRetries] = useState("");
  const [localBatchSize, setLocalBatchSize] = useState("");
  const [localActiveDays, setLocalActiveDays] = useState("");

  // Load saved values into the editable fields once, so "Save" never
  // silently overwrites them with hardcoded defaults.
  useEffect(() => {
    if (prefs?.jd_analysis_retries !== undefined) {
      setLocalRetries(String(prefs.jd_analysis_retries));
    }
    if (prefs?.jd_analysis_batch_size !== undefined) {
      setLocalBatchSize(String(prefs.jd_analysis_batch_size));
    }
    if (prefs?.active_job_days !== undefined) {
      setLocalActiveDays(String(prefs.active_job_days));
    }
  }, [
    prefs?.jd_analysis_retries,
    prefs?.jd_analysis_batch_size,
    prefs?.active_job_days,
  ]);

  const saveWorkspace = () => {
    const days = Number(localActiveDays);
    updatePrefs.mutate(
      { active_job_days: Number.isFinite(days) ? days : undefined },
      {
        onSuccess: () => toast("Workspace activity window saved"),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  return (
    <div className="animate-page max-w-3xl">
      <PageHeader title="Settings" subtitle="Runtime preferences — stored on your workspace and editable here. Backend env values act as fallbacks until you save." />

      <SettingsCard label="General">
        <div className="space-y-4">
          <div>
            <label htmlFor="ws-name" className="mb-1.5 block text-[13px] font-medium text-ink">
              Workspace name
            </label>
            <Input id="ws-name" value={brand.name} disabled aria-describedby="ws-name-hint" />
            <p id="ws-name-hint" className="mt-1 text-[11px] text-text-muted">
              Product token — defined in <code>src/config/brand.ts</code>.
            </p>
          </div>
          <div>
            <p className="mb-1.5 text-[13px] font-medium text-ink">Data source</p>
            <div className="flex items-center gap-2 rounded-md border border-hairline bg-canvas px-3 py-2.5">
              <span className="h-1.5 w-1.5 rounded-full bg-success" aria-hidden="true" />
              <code className="text-[13px] text-ink">{API_BASE_URL}</code>
              <span className="ml-auto text-[11px] font-medium text-success">FastAPI · live</span>
            </div>
            <p className="mt-1 text-[11px] text-text-muted">
              Override with <code>VITE_API_BASE_URL</code> (config/api.ts).
            </p>
          </div>
          <div>
            <label htmlFor="lang" className="mb-1.5 block text-[13px] font-medium text-ink">
              Language
            </label>
            <Select
              id="lang"
              defaultValue="en"
              options={[{ value: "en", label: "English (US)" }]}
              disabled
            />
            <p className="mt-1 text-[11px] text-text-muted">Single locale today — i18n arrives with the backend.</p>
          </div>
        </div>
      </SettingsCard>

      <SettingsCard label="Appearance">
        <div className="space-y-4">
          <div>
            <p className="mb-1.5 text-[13px] font-medium text-ink">Theme</p>
            <div className="flex items-center gap-3">
              <SegmentedControl
                ariaLabel="Theme"
                value="light"
                onChange={() => undefined}
                options={[
                  { value: "light", label: "Light (current)" },
                  { value: "dark", label: "Dark (planned)", disabled: true },
                ]}
              />
            </div>
            <p className="mt-1 text-[11px] text-text-muted">
              Dark mode is tokenized for later; the app ships light-first.
            </p>
          </div>
          <div>
            <p className="mb-1.5 text-[13px] font-medium text-ink">Density</p>
            <SegmentedControl
              ariaLabel="Density"
              value={density}
              onChange={(v) => setDensity(v as typeof density)}
              options={[
                { value: "standard", label: "Standard" },
                { value: "compact", label: "Compact" },
              ]}
            />
          </div>
          <div className="flex items-center justify-between gap-3 rounded-md border border-hairline bg-canvas px-3 py-2.5">
            <div>
              <p className="text-[13px] font-medium text-ink">Motion</p>
              <p className="text-[11px] text-text-muted">
                Transitions & micro-animations. <code>prefers-reduced-motion</code> is always
                respected automatically.
              </p>
            </div>
            <Switch checked={motion} onChange={setMotion} label="Motion" />
          </div>
        </div>
      </SettingsCard>

      <AccountCard />

      <SettingsCard label="Gmail IMAP">
        <div className="space-y-3">
          <div>
            <label htmlFor="gmail-email" className="mb-1.5 block text-[13px] font-medium text-ink">
              Gmail address
            </label>
            <Input
              id="gmail-email"
              type="email"
              value={gmailEmail}
              onChange={(e) => setGmailEmail(e.target.value)}
              placeholder="you@domain.com"
            />
          </div>
          <div>
            <label htmlFor="gmail-password" className="mb-1.5 block text-[13px] font-medium text-ink">
              Gmail app password
            </label>
            <Input
              id="gmail-password"
              type="password"
              value={gmailPassword}
              onChange={(e) => setGmailPassword(e.target.value)}
              placeholder="••••••••••••"
            />
            <p className="mt-1 text-[11px] text-text-muted">
              Stored in the workspace database (masked on read). Changes apply to the next scraper
              run.
            </p>
          </div>
          <div>
            <Button variant="primary" size="sm" onClick={() => saveGmail()} loading={updatePrefs.isPending}>
              Save Gmail
            </Button>
          </div>
        </div>
      </SettingsCard>

      <SettingsCard label="Scraper preferences">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3 rounded-md border border-hairline bg-canvas px-3 py-2.5">
            <div>
              <p className="text-[13px] font-medium text-ink">Delete job mails after extraction</p>
              <p className="text-[11px] text-text-muted">
                Remove processed job emails from Gmail once their JD fields are extracted.
              </p>
            </div>
            <Switch
              checked={prefs?.mail_delete_after_extract ?? false}
              onChange={saveMailDelete}
              label="Delete job mails after extraction"
            />
          </div>
        </div>
      </SettingsCard>

      <SettingsCard label="JD analyzer preferences">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="jd-retries" className="mb-1.5 block text-[13px] font-medium text-ink">
              Analysis retries (0–10)
            </label>
            <Input
              id="jd-retries"
              type="number"
              min={0}
              max={10}
              value={localRetries}
              onChange={(e) => setLocalRetries(e.target.value)}
            />
          </div>
          <div>
            <label htmlFor="jd-batch" className="mb-1.5 block text-[13px] font-medium text-ink">
              Batch size (1–100)
            </label>
            <Input
              id="jd-batch"
              type="number"
              min={1}
              max={100}
              value={localBatchSize}
              onChange={(e) => setLocalBatchSize(e.target.value)}
            />
          </div>
          <div className="sm:col-span-2">
            <Button variant="primary" size="sm" onClick={() => saveAnalyzerPrefs()} loading={updatePrefs.isPending}>
              Save analyzer preferences
            </Button>
          </div>
        </div>
      </SettingsCard>

      <SettingsCard label="Workspace">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="active-days" className="mb-1.5 block text-[13px] font-medium text-ink">
              Active job window (days, 1–365)
            </label>
            <Input
              id="active-days"
              type="number"
              min={1}
              max={365}
              value={localActiveDays}
              onChange={(e) => setLocalActiveDays(e.target.value)}
            />
          </div>
          <div className="flex items-end">
            <Button variant="primary" size="sm" onClick={() => saveWorkspace()} loading={updatePrefs.isPending}>
              Save workspace
            </Button>
          </div>
        </div>
        <p className="mt-2 text-[11px] text-text-muted">
          Jobs discovered more than this many days ago are treated as non-active and hidden from the
          default jobs list (recoverable via the activity filter).
        </p>
      </SettingsCard>

      <JobCleanupCard />

      <ResumesCard />

      <InvitesCard />

      <SettingsCard label="Notifications">
        <div className="space-y-1">
          {NOTIFICATION_KEYS.map(([key, label]) => (
            <div key={key} className="flex items-center justify-between gap-3 rounded-md px-1 py-2">
              <p className="text-[13px] text-ink">{label}</p>
              <Switch
                checked={notify[key] ?? false}
                onChange={(v) => setNotify((n) => ({ ...n, [key]: v }))}
                label={label}
              />
            </div>
          ))}
        </div>
        <div className="mt-3">
          <InfoStrip>
            Notification delivery is not part of the current backend. Toggles are prepare-only
            design — enabling them records a local preference in this session.
          </InfoStrip>
        </div>
      </SettingsCard>

      <p className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-hairline pt-4 text-[12px] text-text-muted">
        <span>
          {brand.name} {brand.version} · {brand.workspace}
        </span>
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex items-center gap-1 font-medium text-brand-hover underline-offset-2 hover:underline"
        >
          <Command size={12} aria-hidden="true" /> Open command palette (⌘K)
        </button>
      </p>
    </div>
  );
}

/* ================================================================== */
/* Job cleanup card (auto-delete toggle + manual "Delete now" run)     */
/* ================================================================== */

function JobCleanupCard() {
  const toast = useToast();
  const prefsQuery = usePreferences();
  const updatePrefs = useUpdatePreferencesMutation();
  const pruneMutation = usePruneOldJobsMutation();

  const prefs = prefsQuery.data?.preferences;

  const [autoDays, setAutoDays] = useState("");
  const [manualDays, setManualDays] = useState("30");
  const [confirmOpen, setConfirmOpen] = useState(false);

  // Load the saved auto-delete window once (never overwrite with a
  // hardcoded default on save — same guard as the analyzer fields).
  useEffect(() => {
    if (prefs?.jobs_auto_delete_days !== undefined) {
      setAutoDays(String(prefs.jobs_auto_delete_days));
    }
  }, [prefs?.jobs_auto_delete_days]);

  const saveAutoWindow = () => {
    const days = Number(autoDays);
    updatePrefs.mutate(
      {
        jobs_auto_delete_days: Number.isFinite(days) ? days : undefined,
      },
      {
        onSuccess: () => toast("Auto-delete window saved"),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  const toggleAutoDelete = (value: boolean) => {
    const days = Number(autoDays);
    updatePrefs.mutate(
      {
        jobs_auto_delete_enabled: value,
        ...(Number.isFinite(days) ? { jobs_auto_delete_days: days } : {}),
      },
      {
        onSuccess: () =>
          toast(
            value
              ? `Auto-delete on — non-applied jobs older than ${days || 30} days will be removed hourly`
              : "Auto-delete off",
          ),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  const runDeleteNow = () => {
    const days = Number(manualDays);
    if (!Number.isFinite(days) || days < 1 || days > 365) {
      toast("Enter a day window between 1 and 365", "error");
      return;
    }
    setConfirmOpen(false);
    pruneMutation.mutate(
      { days },
      {
        onSuccess: (report) =>
          toast(
            report.deleted === 0
              ? `No jobs older than ${days} days to delete`
              : `Deleted ${report.deleted} job(s) older than ${days} days`,
          ),
        onError: (e) => toast((e as ApiError).message, "error"),
      },
    );
  };

  return (
    <SettingsCard label="Job cleanup">
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3 rounded-md border border-hairline bg-canvas px-3 py-2.5">
          <div>
            <p className="text-[13px] font-medium text-ink">
              Auto-delete stale jobs
            </p>
            <p className="text-[11px] text-text-muted">
              Like the mail-deletion toggle: removes non-applied jobs older
              than the window below. Applied jobs (your history) are always
              kept.
            </p>
          </div>
          <Switch
            checked={prefs?.jobs_auto_delete_enabled ?? false}
            onChange={toggleAutoDelete}
            label="Auto-delete stale jobs"
          />
        </div>

        <div>
          <label
            htmlFor="auto-delete-days"
            className="mb-1.5 block text-[13px] font-medium text-ink"
          >
            Auto-delete window (days, 1–365)
          </label>
          <Input
            id="auto-delete-days"
            type="number"
            min={1}
            max={365}
            value={autoDays}
            onChange={(e) => setAutoDays(e.target.value)}
          />
          <div className="mt-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={saveAutoWindow}
              loading={updatePrefs.isPending}
            >
              Save window
            </Button>
          </div>
        </div>

        <div className="rounded-md border border-hairline bg-canvas px-3 py-3">
          <p className="text-[13px] font-medium text-ink">
            Manual cleanup run
          </p>
          <p className="mt-0.5 text-[11px] text-text-muted">
            Runs the same safe delete immediately for the days you choose —
            applied jobs are never deleted.
          </p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <div className="sm:w-40">
              <Input
                aria-label="Delete jobs older than (days)"
                type="number"
                min={1}
                max={365}
                value={manualDays}
                onChange={(e) => setManualDays(e.target.value)}
              />
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setConfirmOpen(true)}
              loading={pruneMutation.isPending}
            >
              Delete jobs older than {manualDays || "…"} days
            </Button>
          </div>
        </div>

        <Modal
          open={confirmOpen}
          onClose={() => setConfirmOpen(false)}
          title="Delete stale jobs?"
        >
          <div className="space-y-4">
            <p className="text-[13px] text-text-secondary">
              This permanently deletes all non-applied jobs discovered more
              than{" "}
              <strong className="text-ink">{manualDays || "—"}</strong> day(s)
              ago. Jobs marked as applied are kept. This cannot be undone.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setConfirmOpen(false)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" onClick={runDeleteNow}>
                Delete now
              </Button>
            </div>
          </div>
        </Modal>
      </div>
    </SettingsCard>
  );
}

/* ================================================================== */
/* Resumes & Google Drive card                                        */
/* ================================================================== */

function ResumesCard() {
  const toast = useToast();
  const resumesQuery = useResumes();
  const createMutation = useCreateResumeMutation();
  const updateMutation = useUpdateResumeMutation();
  const deleteMutation = useDeleteResumeMutation();
  const syncMutation = useSyncResumeMutation();
  const driveStatus = useDriveStatus();
  const connectMutation = useConnectDriveMutation();
  const exchangeMutation = useExchangeDriveTokenMutation();
  const disconnectMutation = useDisconnectDriveMutation();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [code, setCode] = useState("");

  const onPickFile = () => {
    fileInputRef.current?.click();
  };

  const onFileChosen = async (file: File | undefined) => {
    if (!file || file.size === 0) return;
    try {
      await createMutation.mutateAsync({
        file,
        name: name.trim() || undefined,
        description: description.trim() || undefined,
      });
      setName("");
      setDescription("");
      if (fileInputRef.current) fileInputRef.current.value = "";
      toast(`Resume "${file.name}" uploaded`);
    } catch (e) {
      toast((e as ApiError).message, "error");
    }
  };

  const onSync = async () => {
    try {
      const report = await syncMutation.mutateAsync();
      toast(
        `Drive sync complete: +${report.added} added · ~${report.updated} updated · -${report.removed} removed`,
      );
    } catch (e) {
      toast((e as ApiError).message, "error");
    }
  };

  const onConnect = async () => {
    try {
      const { authorization_url } = await connectMutation.mutateAsync();
      const ok = await copyText(authorization_url);
      toast(ok ? "Drive consent URL copied — open it in this browser" : authorization_url, ok ? "success" : "error");
    } catch (e) {
      toast((e as ApiError).message, "error");
    }
  };

  const onExchange = async () => {
    try {
      const res = await exchangeMutation.mutateAsync(code);
      if (res.connected) {
        toast("Google Drive connected");
        setCode("");
      }
    } catch (e) {
      toast((e as ApiError).message, "error");
    }
  };

  const onDisconnect = () => {
    disconnectMutation.mutate(undefined, {
      onSuccess: () => toast("Google Drive disconnected"),
      onError: (e) => toast((e as ApiError).message, "error"),
    });
  };

  const items = resumesQuery.data?.items ?? [];
  const status = driveStatus.data;

  return (
    <SettingsCard label="Resumes & Google Drive">
      <div className="space-y-4">
        <div className="rounded-md border border-hairline bg-canvas px-3 py-2.5">
          <p className="text-[13px] font-medium text-ink">Google Drive resume folder</p>
          {status ? (
            <p className="mt-1 text-[12px] text-text-secondary">
              {status.connected
                ? status.configured
                  ? `Connected · folder ${status.folder_id ?? "—"} · sync mode ${status.sync_mode} (every ${status.interval_minutes} min)`
                  : "Configured client — waiting for OAuth connect"
                : "Not connected yet"}
            </p>
          ) : (
            <Skeleton className="mt-1 h-4 w-56" />
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" icon={<RefreshCw size={14} aria-hidden="true" />} onClick={() => void onSync()} loading={syncMutation.isPending}>
              Sync now
            </Button>
            <Button variant="secondary" size="sm" onClick={() => void onConnect()} loading={connectMutation.isPending}>
              Connect Google Drive
            </Button>
            <Button variant="ghost" size="sm" onClick={onDisconnect} loading={disconnectMutation.isPending}>
              Disconnect
            </Button>
          </div>
          {status?.connected ? (
            <div className="mt-3 flex flex-col gap-2 sm:flex-row">
              <Input
                aria-label="Google OAuth authorization code (manual paste)"
                placeholder="Paste authorization code from the consent redirect"
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
              <Button size="sm" variant="primary" onClick={() => void onExchange()} loading={exchangeMutation.isPending}>
                Exchange code
              </Button>
            </div>
          ) : null}
          <p className="mt-2 text-[11px] text-text-muted">
            Folder resumes live in can be synced from Drive. Auto mode reconciles on a timer; manual
            mode syncs on demand via “Sync now”.
          </p>
        </div>

        <div>
          <p className="mb-2 text-[13px] font-medium text-ink">Resumes ({items.length})</p>
          {resumesQuery.isPending ? (
            <Skeleton className="h-16 w-full" />
          ) : (resumesQuery.data?.items.length ?? 0) === 0 ? (
            <EmptyState
              title="No resumes yet"
              description="Upload a PDF/DOCX resume here, or let the Drive sync pick up the folder."
            />
          ) : (
            <ul className="divide-y divide-hairline rounded-md border border-hairline">
              {items.map((r) => (
                <li key={r.id} className="space-y-2 px-3 py-2.5">
                  <div className="flex items-center gap-3">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[13px] font-medium text-ink">
                        {r.name} {r.is_default ? "★" : ""}
                      </p>
                      <p className="text-[11px] text-text-muted">
                        {r.source} · {r.size ? `${Math.round((r.size / 1024) / 1024)} MB` : "size —"} · updated{" "}
                        {new Date(r.created_at ?? Date.now()).toLocaleDateString()}
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateMutation.mutate(
                          { id: r.id, updates: { is_default: !r.is_default } },
                          { onSuccess: () => toast(r.is_default ? "Default resume cleared" : "Default resume set"), onError: (e) => toast((e as ApiError).message, "error") },
                        )
                      }
                    >
                      {r.is_default ? "Default ✓" : "Set default"}
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        deleteMutation.mutate(r.id, {
                          onSuccess: () => toast("Resume deleted"),
                          onError: (e) => toast((e as ApiError).message, "error"),
                        })
                      }
                    >
                      Delete
                    </Button>
                  </div>
                  <Input
                    aria-label={`Description for ${r.name}`}
                    placeholder="Agent-selection hint (profile this resume targets)"
                    value={r.description ?? ""}
                    onChange={(e) => {
                      const v = e.target.value;
                      updateMutation.mutate(
                        { id: r.id, updates: { description: v } },
                        { onError: (e) => toast((e as ApiError).message, "error") },
                      );
                    }}
                  />
                </li>
              ))}
            </ul>
          )}
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <div className="w-full sm:w-56">
              <Input aria-label="Resume name" placeholder="Resume name (optional)" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="w-full flex-1">
              <Input aria-label="Resume description" placeholder="Description (agent picks by profile match)" value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <Button variant="primary" size="sm" onClick={onPickFile} loading={createMutation.isPending}>
              Upload PDF/DOCX
            </Button>
            {/* Hidden file input — the button above opens this picker. */}
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              onChange={(e) => void onFileChosen(e.target.files?.[0])}
              aria-label="Choose a resume file (PDF or DOCX)"
            />
          </div>
        </div>
      </div>
    </SettingsCard>
  );
}
