import { ChartCard } from "../../components/domain/ChartCard";
import type { TimelinePoint } from "../../types/analysis";

/**
 * Timeline (§17) — three series over the same day axis, hand-rolled SVG
 * like JobsOverTimeChart (no charting framework existed to reuse).
 * Series: discovered (brand), analyzed (success), backend errors (failed).
 */
export function TrendChart({ points }: { points: TimelinePoint[] }) {
  const width = 640;
  const height = 200;
  const pad = { top: 12, right: 12, bottom: 24, left: 30 };
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;

  const max = Math.max(1, ...points.map((p) => Math.max(p.discovered, p.analyzed, p.errors)));

  const x = (i: number) =>
    pad.left + (points.length <= 1 ? innerW / 2 : (i / (points.length - 1)) * innerW);
  const y = (v: number) => pad.top + innerH - (v / max) * innerH;

  const series = [
    { key: "discovered", color: "var(--color-brand)", label: "Discovered" },
    { key: "analyzed", color: "var(--color-success)", label: "Analyzed" },
    { key: "errors", color: "var(--color-failed)", label: "Backend errors" },
  ] as const;

  const hasData = points.some(
    (p) => p.discovered > 0 || p.analyzed > 0 || p.errors > 0,
  );

  const linePath = (key: "discovered" | "analyzed" | "errors") =>
    points
      .map((p, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)} ${y(p[key]).toFixed(1)}`)
      .join(" ");

  return (
    <ChartCard
      title="Activity over time"
      subtitle={`Last ${points.length} days — discovered, analyzed, and backend errors per day`}
    >
      {points.length === 0 || !hasData ? (
        <p className="text-[12px] text-text-muted">
          No activity recorded in this window yet.
        </p>
      ) : (
        <div>
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="h-44 w-full"
            role="img"
            aria-label="Jobs discovered, analyzed and backend errors per day"
          >
            {/* gridlines: 0, half, max */}
            {[0, 0.5, 1].map((f) => (
              <g key={f}>
                <line
                  x1={pad.left}
                  x2={width - pad.right}
                  y1={y(max * f)}
                  y2={y(max * f)}
                  stroke="var(--color-hairline)"
                  strokeWidth="1"
                />
                <text
                  x={pad.left - 4}
                  y={y(max * f) + 3}
                  textAnchor="end"
                  fontSize="9"
                  fill="var(--color-text-muted)"
                >
                  {Math.round(max * f)}
                </text>
              </g>
            ))}

            {series.map((s) => (
              <path
                key={s.key}
                d={linePath(s.key)}
                fill="none"
                stroke={s.color}
                strokeWidth="1.5"
              />
            ))}

            {points.map((p, i) =>
              series.map((s) => (
                <circle
                  key={`${s.key}-${i}`}
                  cx={x(i)}
                  cy={y(p[s.key])}
                  r="2"
                  fill={s.color}
                />
              )),
            )}

            {/* date labels every other day */}
            {points.map((p, i) =>
              i % 2 === 0 ? (
                <text
                  key={`t-${i}`}
                  x={x(i)}
                  y={height - 6}
                  textAnchor="middle"
                  fontSize="9"
                  fill="var(--color-text-muted)"
                >
                  {new Date(`${p.date}T00:00:00`).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                  })}
                </text>
              ) : null,
            )}
          </svg>

          <div className="mt-1 flex flex-wrap gap-4">
            {series.map((s) => (
              <span
                key={s.key}
                className="inline-flex items-center gap-1.5 text-[11px] text-text-secondary"
              >
                <span
                  aria-hidden="true"
                  className="inline-block h-2 w-2 rounded-full"
                  style={{ backgroundColor: s.color }}
                />
                {s.label}
              </span>
            ))}
          </div>
        </div>
      )}
    </ChartCard>
  );
}
