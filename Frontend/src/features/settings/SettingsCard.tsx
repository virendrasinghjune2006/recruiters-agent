import type { ReactNode } from "react";

/** Settings card — hairline section with microcaps label. */
export function Card({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className="mb-4 rounded-lg border border-hairline bg-surface p-5">
      <p className="microcaps mb-4">{label}</p>
      {children}
    </section>
  );
}
