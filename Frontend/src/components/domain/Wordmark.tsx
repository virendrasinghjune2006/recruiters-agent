import { brand } from "../../config/brand";

/** Brand slot: geometric lens/aperture mark + wordmark. Tokenized name. */
export function Wordmark({ collapsed = false, size = "md" }: { collapsed?: boolean; size?: "md" | "lg" }) {
  const markSize = size === "lg" ? 24 : 20;
  if (collapsed) {
    return (
      <span className="flex h-8 w-8 items-center justify-center" aria-label={brand.name}>
        <LensMark size={markSize} />
      </span>
    );
  }
  return (
    <span className="flex items-center gap-2">
      <LensMark size={markSize} />
      <span className={`font-semibold tracking-tight text-ink ${size === "lg" ? "text-[18px]" : "text-[15px]"}`}>
        {brand.name}
      </span>
    </span>
  );
}

export function LensMark({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="var(--color-brand)" strokeWidth="2" />
      <circle cx="12" cy="12" r="4" fill="var(--color-brand)" />
    </svg>
  );
}
