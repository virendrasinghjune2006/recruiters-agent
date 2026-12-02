import { X } from "lucide-react";

/* ------------------------------- Chips -------------------------------- */

export function SkillChip({
  skill,
  onSelect,
  size = "md",
}: {
  skill: string;
  onSelect?: (skill: string) => void;
  size?: "sm" | "md";
}) {
  const cls = `inline-flex items-center rounded-full border bg-surface-alt text-ink font-medium transition-colors duration-(--motion-fast) ${
    size === "sm" ? "px-2 text-[11px] py-0.5" : "px-2.5 text-[13px] py-1"
  } ${
    onSelect
      ? "border-transparent hover:border-brand hover:text-brand cursor-pointer"
      : "border-hairline"
  }`;
  if (onSelect) {
    return (
      <button type="button" onClick={() => onSelect(skill)} className={cls}>
        {skill}
      </button>
    );
  }
  return <span className={cls}>{skill}</span>;
}

export function TagChip({ tag, onSelect }: { tag: string; onSelect?: (tag: string) => void }) {
  const cls =
    "inline-flex items-center rounded-full px-2.5 py-1 text-[12px] font-medium border border-hairline bg-transparent text-text-secondary transition-colors duration-(--motion-fast)";
  if (onSelect) {
    return (
      <button
        type="button"
        onClick={() => onSelect(tag)}
        className={`${cls} hover:border-brand hover:text-brand cursor-pointer`}
      >
        {tag}
      </button>
    );
  }
  return <span className={cls}>{tag}</span>;
}

export function FilterChip({
  label,
  onRemove,
}: {
  label: string;
  onRemove: () => void;
}) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-brand-accent-soft py-1 pl-2.5 pr-1 text-[12px] font-medium text-brand-hover">
      {label}
      <button
        type="button"
        onClick={onRemove}
        aria-label={`Remove filter ${label}`}
        className="rounded-full p-0.5 hover:bg-brand-hover/20 transition-colors"
      >
        <X size={12} aria-hidden="true" />
      </button>
    </span>
  );
}
