/**
 * Structured AI output (spec §6.4).
 * Every block declares where it comes from. A "document" block must carry at
 * least one citation pointing to an existing page; bbox values are copied from
 * the extraction step, never produced by the model.
 */
export type ContentOrigin = "document" | "ai_supplement";

/** [left, top, right, bottom] in PDF points, top-left origin. */
export type BoundingBox = [number, number, number, number];

export interface Citation {
  page: number;
  chunkId?: string;
  bbox?: BoundingBox;
}

export type BlockType =
  | "overview"
  | "explanation"
  | "chapter_summary"
  | "definition"
  | "key_concept"
  | "example"
  | "important_point"
  | "revision_summary";

export interface ContentBlock {
  id: string;
  type: BlockType;
  origin: ContentOrigin;
  text: string;
  citations: Citation[];
}

export type SummaryLevel = "very_simple" | "normal" | "detailed";
export type SummaryLength = "short" | "medium" | "complete";
export type SummaryMode = "text" | "visual" | "complete";

export type ProcessingStatus = "queued" | "processing" | "completed" | "failed";
