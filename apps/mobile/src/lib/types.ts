/** API shapes used by the mobile app (copied from apps/web/lib, see ADR 0006). */

export type Lang = "fr" | "en" | "ar" | "es" | "de" | "it";
export const LANGS: Lang[] = ["fr", "ar", "en", "es", "de", "it"];

export interface CurrentUser {
  id: string;
  email: string;
  display_name: string | null;
  ui_language: Lang;
  summary_language: Lang;
  theme: string;
}

export interface TokenOut {
  token: string;
  expires_at: string;
  user: CurrentUser;
}

export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";

export interface DocumentSummary {
  id: string;
  filename: string;
  status: DocumentStatus;
  page_count: number | null;
  created_at: string;
  job: { status: string; stage: string | null; progress: number; error: string | null } | null;
}

export interface Course {
  id: string;
  title: string;
  subject: string | null;
  created_at: string;
  documents: DocumentSummary[];
}

export interface AIStatus {
  configured: boolean;
  is_mock: boolean;
  may_use_data: boolean;
  daily_limit: number;
  used_today: number;
}

export type SummaryStatus = "pending" | "running" | "done" | "failed";
export type Level = "very_simple" | "normal" | "detailed";
export type Length = "short" | "medium" | "complete";

export interface Citation {
  /** Tutor only: the PDF cited (a course question can cite several). */
  document_id?: string | null;
  page: number;
  quote: string;
  /** Box of the cited passage in PDF points, top-left origin (null when unknown). */
  bbox?: number[] | null;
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
}

export interface SummaryItem {
  id: string;
  document_id: string;
  title: string | null;
  language: Lang;
  level: Level;
  length: Length;
  status: SummaryStatus;
  error_code: string | null;
  is_mock: boolean;
  created_at: string;
}

export interface SummaryDetail extends SummaryItem {
  content: {
    title?: string;
    sections?: { key: string; title: string; blocks: SummaryBlock[] }[];
    gaps?: { page: number | null; note: string }[];
  };
}

export type ItemCitation = { block_id: string; page: number | null };

export interface Question {
  id: string;
  question: string;
  options: string[];
  answer: number;
  explanation: string;
  citations: ItemCitation[];
}

export interface Flashcard {
  id: string;
  front: string;
  back: string;
  citations: ItemCitation[];
  /** Left the learning steps (FSRS "review" state). */
  known: boolean;
  /** Decided by the server clock. */
  is_due: boolean;
  due_at: string | null;
  reviews: number;
  /** Seconds until the next review for each answer. */
  next_intervals: Record<Rating, number>;
}

export const RATINGS = ["again", "hard", "good", "easy"] as const;
export type Rating = (typeof RATINGS)[number];

export interface DueCard extends Flashcard {
  summary_id: string;
  summary_title: string;
  language: Lang;
  document_id: string;
}

export interface DueOut {
  total: number;
  cards: DueCard[];
  /** FSRS fitted to this student's own answers (ADR 0020). */
  personal_schedule: boolean;
  reviews_until_personal: number;
}

export interface RevisionState {
  summary_id: string;
  status: SummaryStatus | null;
  error_code: string | null;
  quiz: {
    id: string;
    title: string;
    questions: Question[];
    best_score: number | null;
    attempts: number;
  } | null;
  flashcards: Flashcard[];
}

export interface QuizResult {
  score: number;
  total: number;
  best_score: number | null;
  attempts: number;
}

export const pagesOf = (citations: { page: number | null }[]) =>
  [...new Set(citations.map((c) => c.page).filter((p): p is number => typeof p === "number"))].sort(
    (a, b) => a - b,
  );

/** One link per cited page, with the box of every passage cited on it, top to bottom. */
export function pageTargets(citations: Citation[]): { page: number; boxes: number[][] }[] {
  const byPage = new Map<number, number[][]>();
  for (const c of citations) {
    if (typeof c.page !== "number") continue;
    byPage.set(c.page, [...(byPage.get(c.page) ?? []), ...(c.bbox ? [c.bbox] : [])]);
  }
  return [...byPage.entries()]
    .sort((a, b) => a[0] - b[0])
    .map(([page, boxes]) => ({ page, boxes: boxes.sort((a, b) => a[1] - b[1]) }));
}

/** Boxes as a route param of the PDF screen ("l,t,r,b;l,t,r,b"), without repeats. */
export const boxParam = (boxes: number[][]): { boxes?: string } =>
  boxes.length ? { boxes: [...new Set(boxes.map((b) => b.join(",")))].join(";") } : {};

export type TutorMode = "ask" | "simpler" | "example";

/** One tutor answer block: same provenance rules as summary blocks (spec §6.4). */
export interface TutorBlock {
  id: string;
  origin: "document" | "ai_supplement";
  text: string;
  citations: Citation[];
}

/** One question and its answer (spec §4.7), answered by a worker and polled. */
export interface TutorTurn {
  id: string;
  /** The question is about one PDF or a whole course: exactly one is set. */
  document_id: string | null;
  course_id: string | null;
  follow_up_of: string | null;
  mode: TutorMode;
  question: string;
  language: Lang;
  status: SummaryStatus;
  error_code: string | null;
  /** null until answered; false = the course does not answer the question. */
  in_course: boolean | null;
  blocks: TutorBlock[];
  is_mock: boolean;
}
