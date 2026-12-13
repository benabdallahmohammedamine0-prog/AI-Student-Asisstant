"use client";

import { useEffect, useState } from "react";
import {
  Check,
  ChevronLeft,
  ChevronRight,
  GraduationCap,
  Layers,
  ListChecks,
  LoaderCircle,
  RefreshCcw,
  RotateCcw,
  ShieldAlert,
  X,
} from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import type { AIStatus } from "@/lib/summaries";
import type { Flashcard, Quiz, QuizResult, RevisionState } from "@/lib/revision";
import { type VisualCitation, pagesOf } from "@/lib/visuals";
import { CitationChip } from "@/components/learning/citation-chip";
import { usePoll } from "@/components/library/use-poll";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const generating = (s: RevisionState) => s.status === "pending" || s.status === "running";

type OnPage = (key: string, page: number) => void;

/**
 * Quiz and flashcards of one summary (spec §4.8). Every question and card names the
 * summary blocks it comes from, so its page chips open the course at the right page.
 */
export function RevisionPanel({
  dict,
  summaryId,
  language,
  onPage,
  describeError,
}: {
  dict: Dictionary;
  summaryId: string;
  language: string;
  onPage: OnPage;
  describeError: (code: string | null | undefined) => string;
}) {
  const t = dict.revision;
  const empty: RevisionState = {
    summary_id: summaryId,
    status: null,
    error_code: null,
    quiz: null,
    flashcards: [],
  };
  const [state, setState] = usePoll<RevisionState>(
    `/summaries/${summaryId}/revision`,
    empty,
    generating,
  );
  const [loaded, setLoaded] = useState(false);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"quiz" | "cards">("quiz");

  useEffect(() => {
    void apiGet<RevisionState>(`/summaries/${summaryId}/revision`).then((r) => {
      if (r.ok) setState(r.data);
      setLoaded(true);
    });
    void apiGet<AIStatus>("/ai/status").then((r) => {
      if (r.ok) setStatus(r.data);
    });
  }, [summaryId, setState]);

  const needsConsent = !!status?.may_use_data;

  async function generate() {
    setBusy(true);
    setError(null);
    const r = await apiPost<RevisionState>(`/summaries/${summaryId}/revision`, {
      accept_data_use: consent,
    });
    setBusy(false);
    if (r.ok) setState(r.data);
    else setError(describeError(r.code));
  }

  async function retry() {
    setBusy(true);
    const r = await apiPost<RevisionState>(`/summaries/${summaryId}/revision/retry`);
    setBusy(false);
    if (r.ok) setState(r.data);
    else setError(describeError(r.code));
  }

  return (
    <section aria-labelledby="revision-title" className="flex flex-col gap-5 border-t pt-8">
      <header className="flex flex-col gap-1">
        <h2 id="revision-title" className="flex items-center gap-2 text-xl font-semibold">
          <GraduationCap className="size-5 text-primary" aria-hidden="true" />
          {t.title}
        </h2>
        <p className="max-w-[70ch] text-sm text-muted-foreground">{t.intro}</p>
      </header>

      {!loaded && (
        <LoaderCircle className="size-5 animate-spin text-muted-foreground" aria-hidden="true" />
      )}

      {loaded && state.status === null && (
        <div className="flex flex-col items-start gap-3">
          {needsConsent && (
            <div className="flex flex-col gap-3 rounded-xl border border-warning/50 bg-warning/10 p-4 text-sm">
              <p className="flex items-center gap-2 font-semibold">
                <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                {dict.summary.consentTitle}
              </p>
              <p className="max-w-[70ch]">{t.consentBody}</p>
              <label className="flex items-start gap-2.5 font-medium">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 size-4 accent-primary"
                />
                {dict.summary.consentCheck}
              </label>
            </div>
          )}
          <Button onClick={generate} disabled={busy || !status || (needsConsent && !consent)}>
            <ListChecks aria-hidden="true" />
            {busy ? dict.summary.sending : t.generate}
          </Button>
          {status && (
            <p className="text-xs text-muted-foreground">
              {format(dict.summary.quota, { used: status.used_today, limit: status.daily_limit })}
            </p>
          )}
        </div>
      )}

      {generating(state) && (
        <p aria-live="polite" className="flex items-center gap-2 text-sm">
          <LoaderCircle className="size-4 animate-spin text-primary" aria-hidden="true" />
          {t.generating}
        </p>
      )}

      {state.status === "failed" && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-destructive/40 p-4">
          <p className="text-sm">{describeError(state.error_code)}</p>
          <Button variant="outline" size="sm" onClick={retry} disabled={busy}>
            <RotateCcw aria-hidden="true" />
            {dict.summary.retry}
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      {state.status === "done" && state.quiz && (
        <div className="flex flex-col gap-4">
          <div role="tablist" aria-label={t.title} className="flex w-fit gap-1 rounded-xl bg-muted p-1">
            {(
              [
                ["quiz", ListChecks, format(t.quizTab, { n: state.quiz.questions.length })],
                ["cards", Layers, format(t.cardsTab, { n: state.flashcards.length })],
              ] as const
            ).map(([key, Icon, label]) => (
              <button
                key={key}
                role="tab"
                type="button"
                aria-selected={tab === key}
                onClick={() => setTab(key)}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium",
                  tab === key ? "bg-card shadow-sm" : "text-muted-foreground hover:text-foreground",
                )}
              >
                <Icon className="size-4" aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          {tab === "quiz" ? (
            <QuizPlayer
              key={state.quiz.id}
              dict={dict}
              quiz={state.quiz}
              language={language}
              onPage={onPage}
              onScored={(q) => setState((s) => ({ ...s, quiz: q }))}
            />
          ) : (
            <CardDeck
              dict={dict}
              cards={state.flashcards}
              language={language}
              onPage={onPage}
              onChange={(card) =>
                setState((s) => ({
                  ...s,
                  flashcards: s.flashcards.map((c) => (c.id === card.id ? card : c)),
                }))
              }
            />
          )}
        </div>
      )}
    </section>
  );
}

function Pages({
  id,
  citations,
  dict,
  onPage,
}: {
  id: string;
  citations: VisualCitation[];
  dict: Dictionary;
  onPage: OnPage;
}) {
  const pages = pagesOf(citations);
  if (pages.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <span>{dict.revision.fromPages}</span>
      {pages.map((page) => (
        <CitationChip
          key={page}
          label={format(dict.summary.citation, { n: page })}
          description={format(dict.summary.citationLabel, { n: page })}
          onClick={() => onPage(`${id}-${page}`, page)}
        />
      ))}
    </div>
  );
}

function QuizPlayer({
  dict,
  quiz,
  language,
  onPage,
  onScored,
}: {
  dict: Dictionary;
  quiz: Quiz;
  language: string;
  onPage: OnPage;
  onScored: (quiz: Quiz) => void;
}) {
  const t = dict.revision;
  const [answers, setAnswers] = useState<(number | null)[]>(() => quiz.questions.map(() => null));
  const [result, setResult] = useState<QuizResult | null>(null);
  const [sending, setSending] = useState(false);
  const answered = answers.filter((a) => a !== null).length;

  async function finish() {
    setSending(true);
    const r = await apiPost<QuizResult>(`/quizzes/${quiz.id}/attempts`, { answers });
    setSending(false);
    if (r.ok) {
      setResult(r.data);
      onScored({ ...quiz, last_score: r.data.score, best_score: r.data.best_score, attempts: r.data.attempts });
    }
  }

  function restart() {
    setAnswers(quiz.questions.map(() => null));
    setResult(null);
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        {quiz.best_score !== null
          ? format(t.best, { score: quiz.best_score, total: quiz.questions.length, n: quiz.attempts })
          : t.howTo}
      </p>
      <ol className="flex flex-col gap-4">
        {quiz.questions.map((q, i) => {
          const chosen = answers[i];
          const shown = chosen !== null;
          return (
            <li key={q.id} className="flex flex-col gap-3 rounded-2xl border bg-card p-5">
              <fieldset className="flex flex-col gap-3" disabled={shown}>
                <legend dir="auto" lang={language} className="mb-1 font-medium">
                  <span className="me-2 text-muted-foreground">{i + 1}.</span>
                  {q.question}
                </legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {q.options.map((option, o) => {
                    const right = shown && o === q.answer;
                    const wrong = shown && o === chosen && o !== q.answer;
                    return (
                      <button
                        key={o}
                        type="button"
                        dir="auto"
                        lang={language}
                        aria-pressed={chosen === o}
                        onClick={() => setAnswers((a) => a.map((x, j) => (j === i ? o : x)))}
                        className={cn(
                          "flex items-start gap-2 rounded-xl border px-3 py-2.5 text-start text-sm",
                          "enabled:hover:border-primary/60 enabled:hover:bg-muted/40",
                          right && "border-success bg-success/10",
                          wrong && "border-destructive bg-destructive/10",
                          shown && !right && !wrong && "opacity-60",
                        )}
                      >
                        {right && <Check className="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />}
                        {wrong && <X className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden="true" />}
                        <span>{option}</span>
                        {right && <span className="sr-only">{t.correct}</span>}
                        {wrong && <span className="sr-only">{t.incorrect}</span>}
                      </button>
                    );
                  })}
                </div>
              </fieldset>
              {shown && (
                <div aria-live="polite" className="flex flex-col gap-2 text-sm">
                  <p className="font-medium">{chosen === q.answer ? t.correct : t.incorrect}</p>
                  {q.explanation && (
                    <p dir="auto" lang={language} className="text-muted-foreground">
                      {q.explanation}
                    </p>
                  )}
                  <Pages id={q.id} citations={q.citations} dict={dict} onPage={onPage} />
                </div>
              )}
            </li>
          );
        })}
      </ol>
      <div className="flex flex-wrap items-center gap-3">
        {result ? (
          <>
            <p aria-live="polite" className="text-lg font-semibold">
              {format(t.score, { score: result.score, total: result.total })}
            </p>
            <Button variant="outline" onClick={restart}>
              <RefreshCcw aria-hidden="true" />
              {t.again}
            </Button>
          </>
        ) : (
          <>
            <Button onClick={finish} disabled={sending || answered < quiz.questions.length}>
              <Check aria-hidden="true" />
              {t.finish}
            </Button>
            <span className="text-sm text-muted-foreground">
              {format(t.progress, { n: answered, total: quiz.questions.length })}
            </span>
          </>
        )}
      </div>
    </div>
  );
}

function CardDeck({
  dict,
  cards,
  language,
  onPage,
  onChange,
}: {
  dict: Dictionary;
  cards: Flashcard[];
  language: string;
  onPage: OnPage;
  onChange: (card: Flashcard) => void;
}) {
  const t = dict.revision;
  const [onlyToReview, setOnlyToReview] = useState(false);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const deck = onlyToReview ? cards.filter((c) => !c.known) : cards;
  const known = cards.filter((c) => c.known).length;
  const card = deck[Math.min(index, Math.max(deck.length - 1, 0))];

  function go(step: number) {
    setFlipped(false);
    setIndex((i) => (deck.length ? (i + step + deck.length) % deck.length : 0));
  }

  async function mark(value: boolean) {
    if (!card) return;
    const r = await apiPut<Flashcard>(`/flashcards/${card.id}/known`, { known: value });
    if (r.ok) {
      onChange(r.data);
      setFlipped(false);
      if (!(onlyToReview && value)) go(1); // in "to review" mode the card leaves the deck
    }
  }

  return (
    <div className="flex max-w-2xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span className="text-muted-foreground">{format(t.knownCount, { n: known, total: cards.length })}</span>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={onlyToReview}
            onChange={(e) => {
              setOnlyToReview(e.target.checked);
              setIndex(0);
              setFlipped(false);
            }}
            className="size-4 accent-primary"
          />
          {t.onlyToReview}
        </label>
      </div>

      {card ? (
        <>
          <button
            type="button"
            onClick={() => setFlipped((f) => !f)}
            aria-label={flipped ? t.showFront : t.showBack}
            className={cn(
              "flex min-h-52 flex-col items-center justify-center gap-3 rounded-2xl border p-8 text-center",
              "transition-colors motion-reduce:transition-none",
              flipped ? "border-primary/50 bg-primary/5" : "bg-card hover:bg-muted/30",
            )}
          >
            <span className="text-xs font-medium text-muted-foreground">
              {flipped ? t.back : t.front}
            </span>
            <span dir="auto" lang={language} aria-live="polite" className={cn(flipped ? "text-base" : "text-xl font-semibold")}>
              {flipped ? card.back : card.front}
            </span>
            {!flipped && <span className="text-xs text-muted-foreground">{t.tapToFlip}</span>}
          </button>
          {flipped && <Pages id={card.id} citations={card.citations} dict={dict} onPage={onPage} />}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button variant="ghost" size="sm" onClick={() => go(-1)} aria-label={t.previous}>
              <ChevronLeft className="rtl:rotate-180" aria-hidden="true" />
            </Button>
            <span className="text-sm text-muted-foreground">
              {format(t.position, { n: Math.min(index, deck.length - 1) + 1, total: deck.length })}
            </span>
            <Button variant="ghost" size="sm" onClick={() => go(1)} aria-label={t.next}>
              <ChevronRight className="rtl:rotate-180" aria-hidden="true" />
            </Button>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => mark(false)}>
              <RotateCcw aria-hidden="true" />
              {t.toReview}
            </Button>
            <Button onClick={() => mark(true)}>
              <Check aria-hidden="true" />
              {t.iKnew}
            </Button>
          </div>
        </>
      ) : (
        <p className="rounded-2xl border bg-card p-6 text-sm">{t.allKnown}</p>
      )}
    </div>
  );
}
