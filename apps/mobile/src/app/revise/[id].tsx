import { router, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Switch, View } from "react-native";
import { colors } from "@/constants/theme";
import { Button, Card, Choice, ErrorText, Loading, Muted, Pill, Screen, T } from "@/components/ui";
import { errorText, fill } from "@/i18n/strings";
import { apiGet, apiPost, apiPut } from "@/lib/api";
import { useSession } from "@/lib/session";
import {
  type AIStatus,
  type Flashcard,
  type Citation,
  type ItemCitation,
  pagesOf,
  type SummaryDetail,
  type QuizResult,
  type RevisionState,
} from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

/** Quiz (scored by the server) and flashcards of one summary (spec §4.8, ADR 0014). */
export default function ReviseScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useSession();
  const [state, setState] = useState<RevisionState | null>(null);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [consent, setConsent] = useState(false);
  const [tab, setTab] = useState<"quiz" | "cards">("quiz");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const r = await apiGet<RevisionState>(`/summaries/${id}/revision`);
    if (r.ok) setState(r.data);
    else setError(errorText(t, r.code));
  }, [id, t]);
  useLoad(load);
  useEffect(() => {
    void apiGet<AIStatus>("/ai/status").then((r) => r.ok && setStatus(r.data));
  }, []);
  usePoll(state?.status === "pending" || state?.status === "running", load);

  // Questions and cards cite summary blocks; the summary gives the PDF and the passage boxes.
  const [source, setSource] = useState<Source | null>(null);
  useEffect(() => {
    void apiGet<SummaryDetail>(`/summaries/${id}`).then((r) => {
      if (!r.ok) return;
      const blocks = new Map<string, Citation[]>();
      for (const section of r.data.content.sections ?? []) {
        for (const block of section.blocks) blocks.set(block.id, block.citations);
      }
      setSource({ documentId: r.data.document_id, blocks });
    });
  }, [id]);

  async function generate(path: string, body?: unknown) {
    setBusy(true);
    setError(null);
    const r = await apiPost<RevisionState>(path, body);
    setBusy(false);
    if (r.ok) setState(r.data);
    else setError(errorText(t, r.code));
  }

  if (!state) {
    return (
      <Screen>
        {error ? <ErrorText>{error}</ErrorText> : <Loading label={t.loading} />}
      </Screen>
    );
  }
  const needsConsent = !!status?.may_use_data;
  return (
    <Screen>
      {state.status === null && (
        <Card style={{ gap: 12 }}>
          {needsConsent && (
            <View style={{ backgroundColor: colors.warningBg, borderRadius: 12, padding: 12, gap: 8 }}>
              <T style={{ fontWeight: "600" }}>{t.consentTitle}</T>
              <T style={{ fontSize: 14 }}>{t.consentBody}</T>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <Switch value={consent} onValueChange={setConsent} accessibilityLabel={t.consentCheck} />
                <T style={{ flex: 1, fontSize: 14 }}>{t.consentCheck}</T>
              </View>
            </View>
          )}
          <Button
            label={t.createRevision}
            busy={busy}
            disabled={!status || (needsConsent && !consent)}
            onPress={() => generate(`/summaries/${id}/revision`, { accept_data_use: consent })}
          />
          {status && <Muted>{fill(t.quota, { used: status.used_today, limit: status.daily_limit })}</Muted>}
        </Card>
      )}
      {(state.status === "pending" || state.status === "running") && (
        <Loading label={t.revisionGenerating} />
      )}
      {state.status === "failed" && (
        <Card>
          <ErrorText>{errorText(t, state.error_code)}</ErrorText>
          <Button variant="outline" label={t.retry} busy={busy} onPress={() => generate(`/summaries/${id}/revision/retry`)} />
        </Card>
      )}
      {error && <ErrorText>{error}</ErrorText>}
      {state.status === "done" && state.quiz && (
        <>
          <Choice<"quiz" | "cards">
            options={[
              { value: "quiz", label: fill(t.quiz, { n: state.quiz.questions.length }) },
              { value: "cards", label: fill(t.cards, { n: state.flashcards.length }) },
            ]}
            value={tab}
            onChange={setTab}
          />
          {tab === "quiz" ? (
            <QuizView key={state.quiz.id} state={state} source={source} onScored={load} />
          ) : (
            <CardsView
              source={source}
              cards={state.flashcards}
              onChange={(card) =>
                setState((s) =>
                  s ? { ...s, flashcards: s.flashcards.map((c) => (c.id === card.id ? card : c)) } : s,
                )
              }
            />
          )}
        </>
      )}
    </Screen>
  );
}

function QuizView({
  state,
  source,
  onScored,
}: {
  state: RevisionState;
  source: Source | null;
  onScored: () => void;
}) {
  const { t } = useSession();
  const quiz = state.quiz!;
  const [answers, setAnswers] = useState<(number | null)[]>(() => quiz.questions.map(() => null));
  const [result, setResult] = useState<QuizResult | null>(null);
  const answered = answers.filter((a) => a !== null).length;

  async function finish() {
    const r = await apiPost<QuizResult>(`/quizzes/${quiz.id}/attempts`, { answers });
    if (r.ok) {
      setResult(r.data);
      onScored();
    }
  }

  return (
    <View style={{ gap: 12 }}>
      {quiz.best_score !== null && (
        <Muted>{fill(t.best, { score: quiz.best_score, total: quiz.questions.length })}</Muted>
      )}
      {quiz.questions.map((q, i) => {
        const chosen = answers[i];
        const shown = chosen !== null;
        return (
          <Card key={q.id}>
            <T style={{ fontWeight: "600" }}>
              {i + 1}. {q.question}
            </T>
            {q.options.map((option, o) => {
              const right = shown && o === q.answer;
              const wrong = shown && o === chosen && o !== q.answer;
              return (
                <Pressable
                  key={o}
                  accessibilityRole="radio"
                  accessibilityState={{ selected: chosen === o, disabled: shown }}
                  accessibilityHint={right ? t.correct : wrong ? t.incorrect : undefined}
                  disabled={shown}
                  onPress={() => setAnswers((a) => a.map((x, j) => (j === i ? o : x)))}
                  style={[styles.option, right && styles.right, wrong && styles.wrong]}
                >
                  <T style={{ fontSize: 15 }}>
                    {right ? "✓ " : wrong ? "✗ " : ""}
                    {option}
                  </T>
                </Pressable>
              );
            })}
            {shown && (
              <View style={{ gap: 4 }}>
                <T style={{ fontWeight: "600" }}>{chosen === q.answer ? t.correct : t.incorrect}</T>
                {q.explanation ? <Muted>{q.explanation}</Muted> : null}
                <PageLinks citations={q.citations} source={source} />
              </View>
            )}
          </Card>
        );
      })}
      {result ? (
        <View style={{ gap: 10 }}>
          <T accessibilityLiveRegion="polite" style={{ fontSize: 20, fontWeight: "700" }}>
            {fill(t.score, { score: result.score, total: result.total })}
          </T>
          <Button
            variant="outline"
            label={t.again}
            onPress={() => {
              setAnswers(quiz.questions.map(() => null));
              setResult(null);
            }}
          />
        </View>
      ) : (
        <>
          <Muted>{fill(t.progress, { n: answered, total: quiz.questions.length })}</Muted>
          <Button label={t.finish} onPress={finish} disabled={answered < quiz.questions.length} />
        </>
      )}
    </View>
  );
}

function CardsView({
  cards,
  source,
  onChange,
}: {
  cards: Flashcard[];
  source: Source | null;
  onChange: (c: Flashcard) => void;
}) {
  const { t } = useSession();
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const card = cards[Math.min(index, cards.length - 1)];
  if (!card) return null;

  async function mark(known: boolean) {
    const r = await apiPut<Flashcard>(`/flashcards/${card.id}/known`, { known });
    if (r.ok) {
      onChange(r.data);
      setFlipped(false);
      setIndex((i) => (i + 1) % cards.length);
    }
  }

  return (
    <View style={{ gap: 12 }}>
      <Muted>
        {fill(t.knownCount, { n: cards.filter((c) => c.known).length, total: cards.length })} ·{" "}
        {fill(t.position, { n: index + 1, total: cards.length })}
      </Muted>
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
        {flipped && <PageLinks citations={card.citations} source={source} />}
      </Pressable>
      <View style={{ flexDirection: "row", gap: 10 }}>
        <View style={{ flex: 1 }}>
          <Button variant="outline" label={t.toReview} onPress={() => mark(false)} />
        </View>
        <View style={{ flex: 1 }}>
          <Button label={t.iKnew} onPress={() => mark(true)} />
        </View>
      </View>
    </View>
  );
}

interface Source {
  documentId: string;
  /** Citations (with passage boxes) of each summary block. */
  blocks: Map<string, Citation[]>;
}

/** "Answer in the course: p. 2": each page opens the PDF at the passage, when known. */
function PageLinks({ citations, source }: { citations: ItemCitation[]; source: Source | null }) {
  const { t } = useSession();
  const pages = pagesOf(citations);
  if (pages.length === 0) return null;
  function open(page: number) {
    if (!source) return;
    // The box of a cited block's passage on that page, if the summary has one.
    const bbox = citations
      .filter((c) => c.page === page)
      .flatMap((c) => source.blocks.get(c.block_id) ?? [])
      .find((c) => c.page === page && c.bbox)?.bbox;
    router.push({
      pathname: "/pdf/[id]",
      params: { id: source.documentId, page: String(page), ...(bbox ? { bbox: bbox.join(",") } : {}) },
    });
  }
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
      <Muted>{t.answerIn}</Muted>
      {pages.map((page) => (
        <Pill
          key={page}
          label={fill(t.page, { n: page })}
          tone="page"
          accessibilityLabel={fill(t.pageLink, { n: page })}
          onPress={source ? () => open(page) : undefined}
        />
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  option: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    padding: 12,
    backgroundColor: colors.white,
  },
  right: { borderColor: colors.success, backgroundColor: colors.successBg },
  wrong: { borderColor: colors.danger, backgroundColor: colors.dangerBg },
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
});
