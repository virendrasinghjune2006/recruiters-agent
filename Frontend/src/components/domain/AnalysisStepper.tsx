import type { AnalysisStatus } from "../../types/job";

const ORDER: AnalysisStatus[] = ["pending", "processing", "completed", "failed"];

/**
 * AnalysisStepper — horizontal 4-step lifecycle strip. Current status is
 * highlighted with its semantic tone; pending steps are dimmed.
 */
export function AnalysisStepper({ status }: { status: AnalysisStatus }) {
  return (
    <ol
      className="flex items-stretch overflow-hidden rounded-md border border-hairline"
      aria-label={`Analysis lifecycle: ${status}`}
    >
      {ORDER.map((step, i) => {
        const active = step === status;
        const reached = i <= ORDER.indexOf(status);
        return (
          <li
            key={step}
            aria-current={active ? "step" : undefined}
            className={`flex flex-1 items-center justify-center gap-2 px-3 py-2.5 text-[12px] font-medium capitalize ${
              i > 0 ? "border-l border-hairline" : ""
            } ${
              active
                ? step === "processing"
                  ? "bg-processing-soft text-processing"
                  : step === "completed"
                    ? "bg-success-soft text-success"
                    : step === "failed"
                      ? "bg-failed-soft text-failed"
                      : "bg-pending-soft text-pending"
                : reached
                  ? "text-ink"
                  : "text-text-muted"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                active
                  ? step === "processing"
                    ? "bg-processing"
                    : step === "completed"
                      ? "bg-success"
                      : step === "failed"
                        ? "bg-failed"
                        : "bg-pending"
                  : "bg-hairline-strong"
              } ${active && step === "processing" ? "animate-dot-pulse" : ""}`}
              aria-hidden="true"
            />
            {step}
          </li>
        );
      })}
    </ol>
  );
}
