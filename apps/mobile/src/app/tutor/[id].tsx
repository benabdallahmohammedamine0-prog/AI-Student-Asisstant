import { Stack, router, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Alert, Platform, StyleSheet, Switch, TextInput, View } from "react-native";
import { colors } from "@/constants/theme";
import {
  blockSide,
  Button,
  Card,
  ContentText,
  ErrorText,
  Loading,
  Muted,
  Pill,
  Screen,
  T,
  Title,
} from "@/components/ui";
import { errorText, fill } from "@/i18n/strings";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import { useSession } from "@/lib/session";
import {
  type AIStatus,
  type DocumentSummary,
  type Lang,
  pageTargets,
  type TutorBlock,
  type TutorMode,
  type TutorTurn,
} from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

const answering = (turn: TutorTurn) => turn.status === "pending" || turn.status === "running";

/**
 * Questions on one PDF (spec §4.7), the same tutor as the website: every "from the
 * course" block shows its pages, checked by the server. The PDF viewer with the
 * highlighted passage stays on the website (link at the bottom).
 */
export default function TutorScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, lang } = useSession();
  const [doc, setDoc] = useState<DocumentSummary | null>(null);
  const [turns, setTurns] = useState<TutorTurn[] | null>(null);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [question, setQuestion] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [d, list] = await Promise.all([
      apiGet<DocumentSummary>(`/documents/${id}`),
      apiGet<TutorTurn[]>(`/documents/${id}/tutor`),
    ]);
    if (d.ok) setDoc(d.data);
    if (list.ok) setTurns(list.data);
    else setError(errorText(t, list.code));
  }, [id, t]);
  useLoad(load);

  const turnCount = turns?.length ?? 0;
  useEffect(() => {
    void apiGet<AIStatus>("/ai/status").then((r) => r.ok && setStatus(r.data));
  }, [turnCount]);

  // Poll only the question being answered, then stop (spec §5).
  const pending = turns?.find(answering) ?? null;
  usePoll(!!pending, async () => {
    if (!pending) return;
    const r = await apiGet<TutorTurn>(`/tutor/${pending.id}`);
    if (r.ok) setTurns((all) => all?.map((x) => (x.id === r.data.id ? r.data : x)) ?? null);
  });

  const needsConsent = !!status?.may_use_data;
  const canSend = !busy && !pending && !(needsConsent && !consent);

  async function send(mode: TutorMode, followUpOf: string | null = null) {
    if (mode === "ask" && !question.trim()) return;
    setBusy(true);
    setError(null);
    const r = await apiPost<TutorTurn>(`/documents/${id}/tutor`, {
      question: mode === "ask" ? question.trim() : "",
      mode,
      follow_up_of: followUpOf,
      language: lang,
      accept_data_use: consent,
    });
    setBusy(false);
    if (r.ok) {
      setTurns((all) => [...(all ?? []), r.data]);
      if (mode === "ask") setQuestion("");
    } else {
      setError(errorText(t, r.code));
    }
  }

  async function retry(turn: TutorTurn) {
    setError(null);
    const r = await apiPost<TutorTurn>(`/tutor/${turn.id}/retry`);
    if (r.ok) setTurns((all) => all?.map((x) => (x.id === r.data.id ? r.data : x)) ?? null);
    else setError(errorText(t, r.code));
  }

  async function clear() {
    const r = await apiDelete(`/documents/${id}/tutor`);
    if (r.ok) setTurns((all) => all?.filter(answering) ?? null);
    else setError(errorText(t, r.code));
  }

  function confirmClear() {
    // Alert.alert has no buttons on react-native-web: the browser's own dialog is used there.
    if (Platform.OS === "web") {
      if (window.confirm(t.clearConfirm)) void clear();
      return;
    }
    Alert.alert(t.clearChat, t.clearConfirm, [
      { text: t.cancel, style: "cancel" },
      { text: t.clearChat, style: "destructive", onPress: () => void clear() },
    ]);
  }

  return (
    <Screen>
      <Stack.Screen options={{ title: t.tutor }} />
      {doc && <Muted>{doc.filename}</Muted>}
      <Title>{t.tutor}</Title>
      <Muted>{t.tutorIntro}</Muted>
      {status?.is_mock && <T style={styles.mock}>{t.mock}</T>}

      {!turns && !error && <Loading label={t.loading} />}
      {turns?.length === 0 && <Muted>{t.tutorEmpty}</Muted>}

      {turns?.map((turn, i) => (
        <View key={turn.id} style={{ gap: 10, marginTop: 8 }}>
          <T style={styles.question}>
            {turn.mode === "simpler"
              ? t.askedSimpler
              : turn.mode === "example"
                ? t.askedExample
                : turn.question}
          </T>
          {answering(turn) && <Loading label={t.tutorThinking} />}
          {turn.status === "failed" && (
            <Card>
              <ErrorText>{errorText(t, turn.error_code)}</ErrorText>
              <Button variant="outline" label={t.retry} onPress={() => void retry(turn)} />
            </Card>
          )}
          {turn.status === "done" && (
            <>
              {turn.in_course === false && <T style={styles.notInCourse}>{t.notInCourse}</T>}
              {turn.blocks.map((block) => (
                <AnswerBlock key={block.id} block={block} lang={turn.language} documentId={id} />
              ))}
              {i === turns.length - 1 && canSend && (
                <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
                  <Button
                    variant="outline"
                    label={t.simpler}
                    onPress={() => void send("simpler", turn.id)}
                  />
                  <Button
                    variant="outline"
                    label={t.example}
                    onPress={() => void send("example", turn.id)}
                  />
                </View>
              )}
            </>
          )}
        </View>
      ))}

      <Card style={{ marginTop: 12, gap: 12 }}>
        {needsConsent && (
          <View style={styles.consent}>
            <T style={{ fontWeight: "600" }}>{t.consentTitle}</T>
            <T style={{ fontSize: 14 }}>{t.tutorConsentBody}</T>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <Switch value={consent} onValueChange={setConsent} accessibilityLabel={t.consentCheck} />
              <T style={{ flex: 1, fontSize: 14 }}>{t.consentCheck}</T>
            </View>
          </View>
        )}
        <TextInput
          style={styles.input}
          placeholder={t.tutorPlaceholder}
          placeholderTextColor={colors.muted}
          value={question}
          onChangeText={setQuestion}
          maxLength={1000}
          multiline
          accessibilityLabel={t.tutorPlaceholder}
        />
        {error && <ErrorText>{error}</ErrorText>}
        <Button
          label={t.send}
          onPress={() => void send("ask")}
          busy={busy}
          disabled={!canSend || !question.trim()}
        />
        {status && (
          <Muted>{fill(t.tutorQuota, { used: status.used_today, limit: status.daily_limit })}</Muted>
        )}
      </Card>

      {!!turns?.length && <Button variant="ghost" label={t.clearChat} onPress={confirmClear} />}
    </Screen>
  );
}

function AnswerBlock({
  block,
  lang,
  documentId,
}: {
  block: TutorBlock;
  lang: Lang;
  documentId: string;
}) {
  const rtl = lang === "ar";
  const { t } = useSession();
  const fromCourse = block.origin === "document";
  const targets = fromCourse ? pageTargets(block.citations) : [];
  return (
    <View
      style={[
        styles.block,
        fromCourse ? blockSide(rtl, 3, colors.course) : blockSide(rtl, 2, colors.ai),
        !fromCourse && styles.ai,
      ]}
    >
      <View style={{ flexDirection: "row", gap: 6, flexWrap: "wrap" }}>
        <Pill label={fromCourse ? t.fromCourse : t.aiSupplement} tone={fromCourse ? "course" : "ai"} />
        {targets.map(({ page, bbox }) => (
          <Pill
            key={page}
            label={fill(t.page, { n: page })}
            tone="page"
            accessibilityLabel={fill(t.pageLink, { n: page })}
            onPress={() =>
              router.push({
                pathname: "/pdf/[id]",
                params: { id: documentId, page: String(page), ...(bbox ? { bbox: bbox.join(",") } : {}) },
              })
            }
          />
        ))}
      </View>
      <ContentText lang={lang}>{block.text}</ContentText>
    </View>
  );
}

const styles = StyleSheet.create({
  // The student's question: an ink note, on the side where lines end.
  question: {
    alignSelf: "flex-end",
    maxWidth: "85%",
    backgroundColor: colors.primary,
    color: colors.white,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 10,
    overflow: "hidden",
  },
  // Ink rule for "from the course"; its side comes from blockSide (language of the text).
  block: { paddingVertical: 4, gap: 6 },
  // Pencil: thinner grey rule and a light wash (React Native has no one-sided dashes).
  ai: { backgroundColor: colors.aiBg, paddingVertical: 8 },
  notInCourse: { backgroundColor: colors.warningBg, padding: 12, borderRadius: 8, fontSize: 14 },
  consent: { backgroundColor: colors.warningBg, borderRadius: 12, padding: 12, gap: 8 },
  input: {
    minHeight: 80,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    paddingHorizontal: 14,
    paddingVertical: 10,
    fontSize: 16,
    backgroundColor: colors.white,
    color: colors.ink,
    textAlignVertical: "top",
  },
  mock: { backgroundColor: colors.warningBg, padding: 12, borderRadius: 8, fontSize: 14 },
});
