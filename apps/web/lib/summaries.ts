/** Shapes returned by /api/v1/summaries and /api/v1/ai/status (backend/app/schemas/summaries.py). */
import type { LanguageCode } from "@ai-study/shared";

export type SummaryStatus = "pending" | "running" | "done" | "failed";
export type SummaryLevel = "very_simple" | "normal" | "detailed";
export type SummaryLength = "short" | "medium" | "complete";
export type SectionKey =
  | "overview"
  | "simple_explanation"
  | "chapter"
  | "definitions"
  | "key_concepts"
  | "examples"
  | "important_points"
  | "final_revision";

export const LEVELS: SummaryLevel[] = ["very_simple", "normal", "detailed"];
export const LENGTHS: SummaryLength[] = ["short", "medium", "complete"];

export interface AIStatus {
  configured: boolean;
  provider: string;
  model: string;
  is_mock: boolean;
  may_use_data: boolean;
  daily_limit: number;
  used_today: number;
}

/** [left, top, right, bottom] in PDF points, origin at the top-left (spec §6.4). */
export type Box = [number, number, number, number];

export interface Citation {
  /** Tutor only: the PDF cited (a course question can cite several). */
  document_id?: string | null;
  page: number;
  chunk_index: number;
  bbox: Box | null;
  quote: string;
  match: "exact" | "approx";
}

export interface SummaryBlock {
  id: string;
  type: "paragraph" | "definition" | "key_point" | "example" | "list" | "table" | "formula";
  origin: "document" | "ai_supplement";
  text: string;
  term?: string;
  items?: string[];
  rows?: string[][];
  citations: Citation[];
  reclassified?: boolean;
  edited?: boolean;
}

export interface SummarySection {
  key: SectionKey;
  title: string;
  blocks: SummaryBlock[];
}

export interface SummaryContent {
  title?: string;
  language?: LanguageCode;
  sections?: SummarySection[];
  gaps?: { page: number | null; note: string }[];
}

export interface SummaryItem {
  id: string;
  document_id: string;
  document_filename: string;
  course_id: string;
  course_title: string;
  title: string | null;
  language: LanguageCode;
  level: SummaryLevel;
  length: SummaryLength;
  status: SummaryStatus;
  error_code: string | null;
  from_cache: boolean;
  is_edited: boolean;
  is_mock: boolean;
  created_at: string;
}

export interface SummaryDetail extends SummaryItem {
  provider: string;
  model: string;
  prompt_version: string;
  finished_at: string | null;
  content: SummaryContent;
}

export interface SearchHit {
  chunk_index: number;
  page_start: number;
  page_end: number;
  text: string;
  bbox: { page: number; bbox: Box } | null;
  score: number;
}

export const isGenerating = (s: Pick<SummaryItem, "status">) =>
  s.status === "pending" || s.status === "running";
