"use client";

import { type ReactNode, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiPost } from "@/lib/api";
import { type Flashcard, type Rating, RATINGS, formatInterval } from "@/lib/revision";
import { type VisualCitation, pagesOf } from "@/lib/visuals";
import { CitationChip } from "@/components/learning/citation-chip";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type OnPage = (key: string, page: number) => void;

// A card answered "again" or still in its learning steps comes back in the same session.
const SAME_SESSION_SECONDS = 20 * 60;

export function Pages({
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

/**
 * Flashcards with spaced repetition (FSRS, scheduled by the server). "To review" is the
 * session: due cards, one at a time; each answer schedules the card and takes it out,
 * unless it is due again within the session. "All cards" browses the whole deck.
 */
export function CardDeck<C extends Flashcard>({
  dict,
  locale,
  cards,
  language,
  onPage,
  onChange,
  context,
  showAllMode = true,
}: {
  dict: Dictionary;
  locale: string;
  cards: C[];
  language: (card: C) => string;
  onPage?: OnPage;
  onChange: (card: C) => void;
  /** Shown above the card, e.g. the course it comes from. */
  context?: (card: C) => ReactNode;
  showAllMode?: boolean;
}) {
  const t = dict.revision;
  const [mode, setMode] = useState<"due" | "all">(() =>
    cards.some((c) => c.is_due) || !showAllMode ? "due" : "all",
  );
  // Session order: ids of the due cards, re-queued at the end when due again soon.
  const [queue, setQueue] = useState(() => cards.filter((c) => c.is_due).map((c) => c.id));
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [done, setDone] = useState(0);

  const byId = new Map(cards.map((c) => [c.id, c]));
  const deck = mode === "due" ? queue.map((id) => byId.get(id)).filter((c): c is C => !!c) : cards;
  const card = mode === "due" ? deck[0] : deck[Math.min(index, Math.max(deck.length - 1, 0))];
  const learned = cards.filter((c) => c.known).length;
  const due = queue.length;

  function switchTo(next: "due" | "all") {
    setMode(next);
    setIndex(0);
    setFlipped(false);
    if (next === "due") setQueue(cards.filter((c) => c.is_due).map((c) => c.id));
  }

  function go(step: number) {
    setFlipped(false);
    setIndex((i) => (deck.length ? (i + step + deck.length) % deck.length : 0));
  }

  async function answer(rating: Rating) {
    if (!card || busy) return;
    const soon = card.next_intervals[rating] <= SAME_SESSION_SECONDS;
    setBusy(true);
    setFailed(false);
    const r = await apiPost<C>(`/flashcards/${card.id}/reviews`, { rating });
    setBusy(false);
    if (!r.ok) {
      setFailed(true);
      return;
    }
    onChange({ ...card, ...r.data });
    setFlipped(false);
    setDone((n) => n + 1);
    if (mode === "due") {
      setQueue((q) => {
        const rest = q.filter((id) => id !== card.id);
        return soon ? [...rest, card.id] : rest;
      });
    } else {
      go(1);
    }
  }

  return (
    <div className="flex max-w-2xl flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span className="text-muted-foreground">
          {showAllMode
            ? format(t.deckStatus, { due, learned, total: cards.length })
            : // A session over several courses: "learned" would only count this set.
              format(t.modeDue, { n: due })}
        </span>
        {showAllMode && (
          <div role="group" aria-label={t.deckMode} className="flex gap-1 rounded-lg border p-1">
            {(["due", "all"] as const).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={mode === m}
                onClick={() => switchTo(m)}
                className={cn(
                  "rounded-md px-3 py-1 text-sm",
                  mode === m ? "bg-primary text-primary-foreground" : "hover:bg-muted",
                )}
              >
                {m === "due" ? format(t.modeDue, { n: due }) : t.modeAll}
              </button>
            ))}
          </div>
        )}
      </div>

      {card ? (
        <>
          {context?.(card)}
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
            <span
              dir="auto"
              lang={language(card)}
              aria-live="polite"
              className={cn(flipped ? "text-base" : "text-xl font-semibold")}
            >
              {flipped ? card.back : card.front}
            </span>
            {!flipped && <span className="text-xs text-muted-foreground">{t.tapToFlip}</span>}
          </button>
          {flipped && onPage && (
            <Pages id={card.id} citations={card.citations} dict={dict} onPage={onPage} />
          )}

          {flipped ? (
            <div className="flex flex-col gap-2">
              <p className="text-sm text-muted-foreground">{t.howWell}</p>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {RATINGS.map((rating) => (
                  <Button
                    key={rating}
                    variant={rating === "good" ? "default" : "outline"}
                    disabled={busy}
                    onClick={() => answer(rating)}
                    className="h-auto flex-col gap-0.5 py-2"
                  >
                    <span>{t.ratings[rating]}</span>
                    <span className="text-xs font-normal opacity-80">
                      {formatInterval(card.next_intervals[rating], locale)}
                    </span>
                  </Button>
                ))}
              </div>
              {failed && <p className="text-sm text-destructive">{t.reviewFailed}</p>}
            </div>
          ) : (
            mode === "all" && (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Button variant="ghost" size="sm" onClick={() => go(-1)} aria-label={t.previous}>
                  <ChevronLeft className="rtl:rotate-180" aria-hidden="true" />
                </Button>
                <span className="text-sm text-muted-foreground">
                  {format(t.position, {
                    n: Math.min(index, deck.length - 1) + 1,
                    total: deck.length,
                  })}
                </span>
                <Button variant="ghost" size="sm" onClick={() => go(1)} aria-label={t.next}>
                  <ChevronRight className="rtl:rotate-180" aria-hidden="true" />
                </Button>
              </div>
            )
          )}
        </>
      ) : (
        <div className="flex flex-col items-start gap-3 rounded-2xl border bg-card p-6 text-sm">
          <p>{done > 0 ? format(t.sessionDone, { n: done }) : t.nothingDue}</p>
          {showAllMode && cards.length > 0 && (
            <Button variant="outline" size="sm" onClick={() => switchTo("all")}>
              {t.modeAll}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
