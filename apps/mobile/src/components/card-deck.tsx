import { type ReactNode, useState } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { colors } from "@/constants/theme";
import { Button, ErrorText, Muted, T } from "@/components/ui";
import { type Strings, fill } from "@/i18n/strings";
import { apiPost } from "@/lib/api";
import { useSession } from "@/lib/session";
import { type Flashcard, RATINGS, type Rating } from "@/lib/types";

// A card answered "again" or still in its learning steps comes back in the same session.
const SAME_SESSION_SECONDS = 20 * 60;

/** "1 min", "10 min", "3 h", "8 j": the largest unit that fits (no Intl units on Hermes). */
export function formatInterval(t: Strings, seconds: number): string {
  const units: [string, number][] = [
    [t.unitYear, 365 * 86400],
    [t.unitMonth, 30 * 86400],
    [t.unitDay, 86400],
    [t.unitHour, 3600],
    [t.unitMin, 60],
  ];
  const [label, size] = units.find(([, s]) => seconds >= s) ?? [t.unitMin, 60];
  return fill(label, { n: Math.max(1, Math.round(seconds / size)) });
}

const RATING_LABEL: Record<Rating, keyof Strings> = {
  again: "rateAgain",
  hard: "rateHard",
  good: "rateGood",
  easy: "rateEasy",
};

/**
 * Flashcards with spaced repetition (FSRS, scheduled by the server), as on the website:
 * "To review" is the session of due cards; each answer schedules the card and takes it
 * out unless it is due again within the session. "All cards" browses the deck.
 */
export function CardDeck<C extends Flashcard>({
  cards,
  onChange,
  context,
  back,
  showAllMode = true,
}: {
  cards: C[];
  onChange: (card: C) => void;
  /** Above the card, e.g. its course. */
  context?: (card: C) => ReactNode;
  /** Under the answer, e.g. links to the course pages. */
  back?: (card: C) => ReactNode;
  showAllMode?: boolean;
}) {
  const { t } = useSession();
  const [mode, setMode] = useState<"due" | "all">(() =>
    cards.some((c) => c.is_due) || !showAllMode ? "due" : "all",
  );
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

  function switchTo(next: "due" | "all") {
    setMode(next);
    setIndex(0);
    setFlipped(false);
    if (next === "due") setQueue(cards.filter((c) => c.is_due).map((c) => c.id));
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
      setIndex((i) => (i + 1) % cards.length);
    }
  }

  return (
    <View style={{ gap: 12 }}>
      <Muted>
        {showAllMode
          ? fill(t.deckStatus, { due: queue.length, learned, total: cards.length })
          : // A session over several courses: "learned" would only count this set.
            fill(t.modeDue, { n: queue.length })}
      </Muted>
      {showAllMode && (
        <View style={{ flexDirection: "row", gap: 8 }}>
          {(["due", "all"] as const).map((m) => (
            <View key={m} style={{ flex: 1 }}>
              <Button
                variant={mode === m ? undefined : "outline"}
                label={m === "due" ? fill(t.modeDue, { n: queue.length }) : t.modeAll}
                onPress={() => switchTo(m)}
              />
            </View>
          ))}
        </View>
      )}

      {card ? (
        <>
          {context?.(card)}
          <Pressable
            accessibilityRole="button"
            accessibilityHint={t.tapToFlip}
            onPress={() => setFlipped((f) => !f)}
            style={[styles.flash, flipped && styles.flashBack]}
          >
            <Muted>{flipped ? t.answer : t.question}</Muted>
            <T style={{ fontSize: flipped ? 17 : 21, fontWeight: flipped ? "400" : "600", textAlign: "center" }}>
              {flipped ? card.back : card.front}
            </T>
            {!flipped && <Muted>{t.tapToFlip}</Muted>}
            {flipped && back?.(card)}
          </Pressable>
          {flipped ? (
            <View style={{ gap: 8 }}>
              <Muted>{t.howWell}</Muted>
              <View style={styles.ratings}>
                {RATINGS.map((rating) => (
                  <View key={rating} style={styles.rating}>
                    <Button
                      variant={rating === "good" ? undefined : "outline"}
                      label={`${t[RATING_LABEL[rating]] as string} · ${formatInterval(t, card.next_intervals[rating])}`}
                      disabled={busy}
                      onPress={() => answer(rating)}
                    />
                  </View>
                ))}
              </View>
              {failed && <ErrorText>{t.reviewFailed}</ErrorText>}
            </View>
          ) : (
            mode === "all" && <Muted>{fill(t.position, { n: Math.min(index, deck.length - 1) + 1, total: deck.length })}</Muted>
          )}
        </>
      ) : (
        <View style={{ gap: 10 }}>
          <T>{done > 0 ? fill(t.sessionDone, { n: done }) : t.nothingDue}</T>
          {showAllMode && cards.length > 0 && (
            <Button variant="outline" label={t.modeAll} onPress={() => switchTo("all")} />
          )}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  flash: {
    minHeight: 220,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
    padding: 24,
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
  },
  flashBack: { borderColor: colors.primary, backgroundColor: colors.highlightSoft },
  ratings: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  rating: { flexBasis: "47%", flexGrow: 1 },
});
