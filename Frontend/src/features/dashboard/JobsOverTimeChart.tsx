import { useMemo, useState } from "react";
import { ChartCard } from "../../components/domain/ChartCard";
import { Skeleton } from "../../components/ui/Skeleton";
import { SegmentedControl } from "../../components/ui/SegmentedControl";
import { binJobsByDay, type ChartBin } from "./use-aggregates";
import type { Job } from "../../types/job";

type Range = "7D" | "30D" | "90D";
const DAYS: Record<Range, 7 | 30 | 90> = { "7D": 7, "30D": 30, "90D": 90 };

/**
 * Jobs-over-time — minimal SVG area chart derived from `discovered_at`.
 * Brand line, `#EEF1EC` gridlines (token: surface-alt), hover tooltip.
 */
export function JobsOverTimeChart({
  jobs,
  isPending,
}: {
  jobs?: Job[];
  isPending: boolean;
}) {
  const [range, setRange] = useState<Range>("30D");
  const [hover, setHover] = useState<number | null>(null);

  const { bins } = useMemo(
    () => binJobsByDay(jobs ?? [], DAYS[range]),
    [jobs, range],
  );

  const W = 560;
  const H = 180;
  const PAD_B = 22;
  const PAD_T = 8;

  const max = Math.max(1, ...bins.map((b) => b.count));
  const x = (i: number) => (i / Math.max(1, bins.length - 1)) * (W - 8) + 4;
  const y = (v: number) => H - PAD_B - (v / max) * (H - PAD_B - PAD_T);

  const linePath = useMemo(() => {
    if (bins.length < 2) return "";
    return bins
      .map(
        (b, i) =>
          `${i === 0 ? "M" : "L"}${(i / Math.max(1, bins.length - 1)) * (W - 8) + 4},${
            H - PAD_B - (b.count / max) * (H - PAD_B - PAD_T)
          }`,
      )
      .join(" ");
  }, [bins, max]);

  const areaPath = useMemo(() => {
    if (!linePath) return "";
    const lastX = (bins.length - 1) / Math.max(1, bins.length - 1) * (W - 8) + 4;
    return `${linePath} L${lastX},${H - PAD_B} L4,${H - PAD_B} Z`;
  }, [linePath, bins.length]);

  const xTickEvery = range === "7D" ? 1 : range === "30D" ? 7 : 15;

  return (
    <ChartCard
      title="Jobs over time"
      subtitle={`Discovered per day · derived from GET /jobs${hover !== null && bins[hover] ? ` · ${bins[hover].label} · ${bins[hover].count} new` : ""}`}
      actions={
        <SegmentedControl
          size="sm"
          ariaLabel="Chart range"
          value={range}
          onChange={setRange}
          options={[
            { value: "7D", label: "7D" },
            { value: "30D", label: "30D" },
            { value: "90D", label: "90D" },
          ]}
        />
      }
    >
      {isPending ? (
        <Skeleton className="h-44 w-full" />
      ) : bins.every((b) => b.count === 0) ? (
        <p className="flex h-44 items-center justify-center text-[13px] text-text-muted">
          No data for this range yet.
        </p>
      ) : (
        <div className="relative">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="h-44 w-full animate-fade"
            role="img"
            aria-label={`Jobs discovered per day over the last ${DAYS[range]} days`}
          >
            {[0.25, 0.5, 0.75, 1].map((f) => (
              <line
                key={f}
                x1="4"
                x2={W - 4}
                y1={PAD_T + (H - PAD_B - PAD_T) * (1 - f)}
                y2={PAD_T + (H - PAD_B - PAD_T) * (1 - f)}
                stroke="var(--color-surface-alt)"
                strokeWidth="1"
              />
            ))}
            <line x1="4" x2={W - 4} y1={H - PAD_B} y2={H - PAD_B} stroke="var(--color-hairline)" />
            <path d={areaPath} fill="var(--color-brand)" opacity="0.12" />
            <path
              d={linePath}
              fill="none"
              stroke="var(--color-brand)"
              strokeWidth="2"
              strokeLinejoin="round"
              strokeLinecap="round"
            />
            {bins.map((b, i) =>
              i % xTickEvery === 0 || i === bins.length - 1 ? (
                <text
                  key={b.date}
                  x={x(i)}
                  y={H - 6}
                  textAnchor="middle"
                  className="fill-[var(--color-text-muted)] text-[10px] tabular-nums"
                >
                  {b.label}
                </text>
              ) : null,
            )}
            {hover !== null && bins[hover] ? (
              <g>
                <line x1={x(hover)} x2={x(hover)} y1={PAD_T} y2={H - PAD_B} stroke="var(--color-brand-accent)" strokeDasharray="2 3" />
                <circle cx={x(hover)} cy={y(bins[hover].count)} r="3.5" fill="var(--color-brand)" stroke="#fff" />
              </g>
            ) : null}
            {bins.map((b, i) => (
              <rect
                key={`hit-${b.date}`}
                x={x(i) - (W / bins.length) / 2}
                y="8"
                width={W / bins.length}
                height={H - PAD_B - 8}
                fill="transparent"
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
              />
            ))}
          </svg>
        </div>
      )}
    </ChartCard>
  );
}

export type { ChartBin };
