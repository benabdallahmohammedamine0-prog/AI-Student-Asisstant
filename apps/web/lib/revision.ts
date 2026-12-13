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
  known: boolean;
};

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
  created_at: string;
};
