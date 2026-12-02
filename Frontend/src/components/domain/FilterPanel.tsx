import { X } from "lucide-react";
import type { ReactNode } from "react";
import { FilterChip } from "../ui/Chips";
import { SegmentedControl } from "../ui/SegmentedControl";
import { Input } from "../ui/Input";

/**
 * ActiveFilterChips — row of removable chips above results + "Clear all".
 */
export function ActiveFilterChips({
  chips,
  onClearAll,
}: {
  chips: { key: string; label: string; onRemove: () => void }[];
  onClearAll: () => void;
}) {
  if (chips.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      {chips.map((c) => (
        <FilterChip key={c.key} label={c.label} onRemove={c.onRemove} />
      ))}
      <button
        type="button"
        onClick={onClearAll}
        className="text-[12px] font-medium text-brand-hover underline-offset-2 hover:underline"
      >
        Clear all
      </button>
    </div>
  );
}

/** Section wrapper inside the filter panel. */
export function FilterSection({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="border-b border-hairline py-4 first:pt-0 last:border-b-0">
      <p className="microcaps mb-2">{label}</p>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

/** Reusable segmented tri-state for Any/Yes/No boolean filters. */
export type TriState = "any" | "yes" | "no";

export function TriStateSegments({
  value,
  onChange,
  label,
}: {
  value: TriState;
  onChange: (v: TriState) => void;
  label: string;
}) {
  return (
    <SegmentedControl
      size="sm"
      ariaLabel={label}
      value={value}
      onChange={(v) => onChange(v as TriState)}
      options={[
        { value: "any", label: "Any" },
        { value: "yes", label: "Yes" },
        { value: "no", label: "No" },
      ]}
    />
  );
}

/**
 * Quick inline search input used above results (search applies with a
 * small debounce at the caller).
 */
export function SearchInput({
  value,
  onChange,
  onClear,
  placeholder,
}: {
  value: string;
  onChange: (v: string) => void;
  onClear?: () => void;
  placeholder?: string;
}) {
  return (
    <div className="relative w-full">
      <Input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder ?? "Search jobs"}
        aria-label="Search jobs"
        className="pr-8"
      />
      {value && onClear ? (
        <button
          type="button"
          aria-label="Clear search"
          onClick={onClear}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-full p-1 text-text-muted transition-colors hover:bg-surface-alt hover:text-ink"
        >
          <X size={14} aria-hidden="true" />
        </button>
      ) : null}
    </div>
  );
}
