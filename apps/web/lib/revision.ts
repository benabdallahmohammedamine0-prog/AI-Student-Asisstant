/** Quiz and flashcards of a summary (API: /summaries/{id}/revision). */

import type { VisualCitation } from "./visuals";

export type Question = {
  id: string;
  question: string;
  options: string[];
  answer: number; // checked on the server too: scores come from POST /quizzes/{id}/attempts
  explanation: string;
  citations: VisualCitation[];
};

export type Quiz = {
  id: string;
  title: string;
  questions: Question[];
  last_score: number | null;
  best_score: number | null;
  attempts: number;
};

export type Flashcard = {
  id: string;
  front: string;
  back: string;
  citations: VisualCitation[];
  /** Left the learning steps (FSRS "review" state). */
  known: boolean;
  /** Decided by the server clock. */
  is_due: boolean;
  due_at: string | null;
  reviews: number;
  /** Seconds until the next review for each answer. */
  next_intervals: Record<Rating, number>;
};

export const RATINGS = ["again", "hard", "good", "easy"] as const;
export type Rating = (typeof RATINGS)[number];

export type DueCard = Flashcard & {
  summary_id: string;
  summary_title: string;
  language: string;
  document_id: string;
};

export type DueOut = {
  total: number;
  cards: DueCard[];
  /** FSRS fitted to this student's own answers (ADR 0020). */
  personal_schedule: boolean;
  reviews_until_personal: number;
};

/** "1 min", "10 min", "3 h", "8 j", "2 mois": the largest unit that fits, in the UI language. */
export function formatInterval(seconds: number, locale: string): string {
  const units: [string, number][] = [
    ["year", 365 * 86400],
    ["month", 30 * 86400],
    ["day", 86400],
    ["hour", 3600],
    ["minute", 60],
  ];
  const [unit, size] = units.find(([, s]) => seconds >= s) ?? ["minute", 60];
  const value = Math.max(1, Math.round(seconds / size));
  return new Intl.NumberFormat(locale, { style: "unit", unit, unitDisplay: "short" }).format(value);
}

export type RevisionState = {
  summary_id: string;
  status: "pending" | "running" | "done" | "failed" | null;
  error_code: string | null;
  quiz: Quiz | null;
  flashcards: Flashcard[];
};

export type QuizResult = {
  score: number;
  total: number;
  results: boolean[];
  best_score: number | null;
  attempts: number;
};

export type RevisionListItem = {
  summary_id: string;
  summary_title: string;
  language: string;
  quiz_id: string;
  questions: number;
  best_score: number | null;
  cards: number;
  known_cards: number;
  due_cards: number;
  created_at: string;
};

/** The summary's flashcards as an Anki text file (same-origin, the session cookie goes along). */
export const ankiFileUrl = (summaryId: string) => `/api/v1/summaries/${summaryId}/flashcards/anki`;
