"use client";

import { useEffect, useState } from "react";
import { Download, FileDown, LoaderCircle } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiGet, apiPost } from "@/lib/api";
import { POLL_MS } from "@/lib/library";
import { type ExportJob, exportFileUrl, exportInProgress } from "@/lib/exports";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * "Export as PDF": the server prints the summary as it is now (edits, diagrams, mind
 * map) in Chromium, then offers the file. A new export replaces the previous one.
 */
export function ExportButton({ dict, summaryId }: { dict: Dictionary; summaryId: string }) {
  const t = dict.exports;
  const [job, setJob] = useState<ExportJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [asked, setAsked] = useState(false);

  useEffect(() => {
    void apiGet<ExportJob | null>(`/summaries/${summaryId}/exports/latest`).then((r) => {
      if (r.ok) setJob(r.data);
    });
  }, [summaryId]);

  const running = exportInProgress(job);
  useEffect(() => {
    if (!running || !job) return;
    const timer = window.setInterval(async () => {
      if (document.hidden) return;
      const r = await apiGet<ExportJob>(`/exports/${job.id}`);
      if (r.ok) setJob(r.data);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [running, job]);

  async function start() {
    setError(null);
    setAsked(true);
    const r = await apiPost<ExportJob>(`/summaries/${summaryId}/exports`);
    if (r.ok) setJob(r.data);
    else setError((t.errors as Record<string, string>)[r.code] ?? t.errors.unknown);
  }

  const ready = job?.status === "succeeded";
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onClick={start} disabled={running}>
        {running ? (
          <LoaderCircle className="animate-spin" aria-hidden="true" />
        ) : (
          <FileDown aria-hidden="true" />
        )}
        {running ? t.working : ready ? t.again : t.export}
      </Button>
      {ready && (
        <a
          href={exportFileUrl(job.id)}
          className={cn(buttonVariants({ size: "sm" }))}
          download
          // Open the new file automatically only right after the student asked for it.
          ref={(el) => {
            if (el && asked) {
              setAsked(false);
              el.click();
            }
          }}
        >
          <Download aria-hidden="true" />
          {job.page_count ? format(t.downloadPages, { n: job.page_count }) : t.download}
        </a>
      )}
      <span aria-live="polite" className="text-xs text-muted-foreground">
        {job?.status === "failed" ? t.errors.export_failed : ""}
      </span>
      {error && (
        <p role="alert" className="w-full text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
