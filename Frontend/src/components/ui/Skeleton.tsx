/** Skeleton block with shimmer (loading states follow real layout shapes). */
export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`rounded-md bg-surface-alt animate-shimmer ${className}`}
    />
  );
}

export function Spinner({ size = 16 }: { size?: number }) {
  return <span className="inline-block animate-spin" style={{ width: size, height: size }} />;
}
