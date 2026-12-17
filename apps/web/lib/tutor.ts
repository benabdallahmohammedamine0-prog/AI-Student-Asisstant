import type { LanguageCode } from "@ai-study/shared";
import type { Citation } from "@/lib/summaries";

export type TutorMode = "ask" | "simpler" | "example";

/** One answer block: same provenance rules as summary blocks (spec §6.4). */
export interface TutorBlock {
  id: string;
  origin: "document" | "ai_supplement";
  text: string;
  citations: Citation[];
  reclassified?: boolean;
}

/** One question and its answer (spec §4.7). Answered by a worker, then polled. */
export interface TutorTurn {
  id: string;
  document_id: string;
  follow_up_of: string | null;
  mode: TutorMode;
  question: string;
  language: LanguageCode;
  status: "pending" | "running" | "done" | "failed";
  error_code: string | null;
  /** null until answered; false = the course does not answer the question. */
  in_course: boolean | null;
  blocks: TutorBlock[];
  is_mock: boolean;
  created_at: string;
}

export const isAnswering = (turn: TutorTurn) =>
  turn.status === "pending" || turn.status === "running";
