import { CircleAlert, CircleCheck, LoaderCircle, Upload } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import type { DocumentStatus, Job } from "@/lib/library";
import { cn } from "@/lib/utils";

const STYLE = {
  ready: { icon: CircleCheck, className: "text-success" },
  processing: { icon: LoaderCircle, className: "text-primary" },
  failed: { icon: CircleAlert, className: "text-destructive" },
  uploaded: { icon: Upload, className: "text-muted-foreground" },
} as const;

type Labels = Dictionary["library"];

export function stageLabel(labels: Labels, job: Job | null): string | null {
  if (!job?.stage) return null;
  return (labels.stage as Record<string, string>)[job.stage] ?? null;
}

export function errorLabel(labels: Labels, code: string | null | undefined): string {
  const errors = labels.errors as Record<string, string>;
  return errors[code ?? "unknown"] ?? errors.unknown;
}

/** Status line with the current step and a progress bar while the PDF is analysed. */
export function DocStatus({
  labels,
  status,
  job,
  align = "start",
}: {
  labels: Labels;
  status: DocumentStatus;
  job: Job | null;
  align?: "start" | "end";
}) {
  const { icon: Icon, className } = STYLE[status];
  const processing = status === "processing" || status === "uploaded";
  const progress = job?.progress ?? 0;
  const stage = stageLabel(labels, job);
  return (
    <div className={cn("flex flex-col gap-1.5", align === "end" ? "sm:items-end" : "items-start")}>
      <span className={cn("inline-flex items-center gap-1.5 text-sm font-medium", className)}>
        <Icon className={cn("size-4", processing && "animate-spin")} aria-hidden="true" />
        {labels.status[status]}
        {processing && <span className="tabular-nums">{progress} %</span>}
      </span>
      {processing && (
        <>
          <span
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={progress}
            aria-label={labels.status.processing}
            className="h-1 w-36 overflow-hidden rounded-full bg-muted"
          >
            <span
              className="block h-full rounded-full bg-primary transition-[width] duration-500"
              style={{ width: `${Math.max(progress, 3)}%` }}
            />
          </span>
          {stage && <span className="text-xs text-muted-foreground">{stage}</span>}
        </>
      )}
      {status === "failed" && job?.error && (
        <span className="max-w-xs text-xs text-destructive">{errorLabel(labels, job.error)}</span>
      )}
    </div>
  );
}
