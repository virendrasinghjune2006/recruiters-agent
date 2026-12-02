import type { ReactNode } from "react";

/* Switch (Settings), Checkbox (filters) — restrained, tokenized. */

export function Switch({
  checked,
  onChange,
  label,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <label className={`inline-flex cursor-pointer items-center gap-3 ${disabled ? "opacity-50" : ""}`}>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-5 w-9 rounded-full border transition-colors duration-(--motion-base) ${
          checked ? "border-brand bg-brand" : "border-hairline bg-surface-alt"
        }`}
      >
        <span
          className={`absolute top-0.5 h-3.5 w-3.5 rounded-full bg-surface shadow-card transition-all duration-(--motion-base) ${
            checked ? "left-[18px]" : "left-0.5"
          }`}
          aria-hidden="true"
        />
      </button>
      <span className="text-[13px] text-ink">{label}</span>
    </label>
  );
}

export function Checkbox({
  checked,
  onChange,
  label,
  count,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  count?: number;
}) {
  return (
    <label className="flex min-h-[36px] cursor-pointer items-center justify-between gap-3 rounded-md px-2 py-1.5 transition-colors hover:bg-surface-alt">
      <span className="flex items-center gap-2.5">
        <button
          type="button"
          role="checkbox"
          aria-checked={checked}
          aria-label={label}
          onClick={() => onChange(!checked)}
          className={`flex h-[18px] w-[18px] items-center justify-center rounded-[5px] border transition-colors duration-(--motion-fast) ${
            checked ? "border-brand bg-brand" : "border-hairline bg-surface"
          }`}
        >
          {checked ? (
            <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
              <path d="M1.5 5.2 4 7.5 8.5 2.6" fill="none" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          ) : null}
        </button>
        <span className="text-[13px] text-ink">{label}</span>
      </span>
      {count !== undefined ? (
        <span className="rounded-full bg-surface-alt px-2 py-0.5 text-[11px] font-medium text-text-muted tabular-nums">
          {count}
        </span>
      ) : null}
    </label>
  );
}

export function Radio({ checked, onChange, label }: { checked: boolean; onChange: () => void; label: string }) {
  return (
    <label className="flex min-h-[36px] cursor-pointer items-center gap-2.5 rounded-md px-2 py-1.5 transition-colors hover:bg-surface-alt">
      <span
        role="radio"
        aria-checked={checked}
        aria-label={label}
        tabIndex={0}
        onClick={onChange}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            onChange();
          }
        }}
        className={`flex h-[18px] w-[18px] items-center justify-center rounded-full border transition-colors duration-(--motion-fast) ${
          checked ? "border-brand" : "border-hairline bg-surface"
        }`}
      >
        {checked ? <span className="h-2.5 w-2.5 rounded-full bg-brand" /> : null}
      </span>
      <span className="text-[13px] text-ink">{label}</span>
    </label>
  );
}

export function InfoStrip({ children, icon }: { children: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex items-start gap-2.5 rounded-md border border-hairline bg-surface-alt px-3.5 py-3 text-[12px] leading-5 text-text-secondary">
      {icon ?? null}
      <p>{children}</p>
    </div>
  );
}
