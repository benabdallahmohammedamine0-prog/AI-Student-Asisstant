/** Shapes returned by /api/v1/courses and /api/v1/documents (backend/app/schemas/documents.py). */
import type { LanguageCode } from "@ai-study/shared";

export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";

export interface Job {
  status: JobStatus;
  stage: string | null;
  progress: number;
  error: string | null;
}

export interface DocumentSummary {
  id: string;
  filename: string;
  status: DocumentStatus;
  page_count: number | null;
  created_at: string;
  job: Job | null;
}

export interface DocumentDetail extends DocumentSummary {
  course_id: string;
  course_title: string;
  size_bytes: number;
  language: LanguageCode | null;
  unreadable_pages: number[];
  ocr_pages: number;
  /** Passage embeddings are ready: search by meaning is available. */
  search_ready: boolean;
}

export interface Course {
  id: string;
  title: string;
  subject: string | null;
  created_at: string;
  updated_at: string;
  documents: DocumentSummary[];
}

export type Block = {
  type:
    | "title"
    | "heading"
    | "paragraph"
    | "list_item"
    | "table"
    | "figure"
    | "formula"
    | "caption"
    | "footnote"
    | "code";
  text: string;
  level?: number;
  rows?: string[][];
  bbox: [number, number, number, number];
  continuation?: boolean;
};

export interface Page {
  number: number;
  width: number | null;
  height: number | null;
  text: string | null;
  has_text_layer: boolean;
  ocr_used: boolean;
  is_unreadable: boolean;
  blocks: Block[];
}

export interface PagesResponse {
  document_id: string;
  page_count: number | null;
  pages: Page[];
}

export const MAX_UPLOAD_MB = 50;
export const POLL_MS = 2500; // spec §5: the client polls every 2–3 seconds

export function isProcessing(doc: Pick<DocumentSummary, "status">): boolean {
  return doc.status === "processing" || doc.status === "uploaded";
}

/** Overall status of a course: the "worst" state of its documents. */
export function courseStatus(course: Course): DocumentStatus {
  const statuses = course.documents.map((d) => d.status);
  if (statuses.some((s) => s === "processing" || s === "uploaded")) return "processing";
  if (statuses.some((s) => s === "failed")) return "failed";
  return "ready";
}
