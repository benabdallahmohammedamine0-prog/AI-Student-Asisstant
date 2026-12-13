/** PDF exports of a summary (API: /summaries/{id}/exports, /exports). */

export type ExportJob = {
  id: string;
  summary_id: string;
  status: "queued" | "running" | "succeeded" | "failed";
  error_code: string | null;
  size_bytes: number | null;
  page_count: number | null;
  created_at: string;
  finished_at: string | null;
};

export type ExportListItem = ExportJob & { summary_title: string; language: string };

export const exportFileUrl = (id: string) => `/api/v1/exports/${id}/file`;

export const exportInProgress = (job: ExportJob | null) =>
  job !== null && (job.status === "queued" || job.status === "running");
