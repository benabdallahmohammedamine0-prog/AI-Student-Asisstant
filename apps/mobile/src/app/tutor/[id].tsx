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
  type Course,
  type DocumentSummary,
  type Lang,
  pageTargets,
  type TutorBlock,
  type TutorMode,
  type TutorTurn,
} from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

const answering = (turn: TutorTurn) => turn.status === "pending" || turn.status === "running";

/** Short name for a page pill: no ".pdf", cut when long (the full name is in its label). */
function shortFileName(filename: string): string {
  const name = filename.replace(/\.pdf$/i, "");
  return name.length > 24 ? `${name.slice(0, 23).trimEnd()}…` : name;
}

/**
 * Questions on one PDF or, with `scope=course`, on every PDF of a course (spec §4.7), the
 * same tutor as the website: every "from the course" block shows its pages, checked by
 * the server, and opens the PDF on the highlighted passage.
 */
export default function TutorScreen() {
  const { id, scope } = useLocalSearchParams<{ id: string; scope?: string }>();
  const { t, lang } = useSession();
  const wholeCourse = scope === "course";
  const base = `/${wholeCourse ? "courses" : "documents"}/${id}`;
  const [name, setName] = useState<string | null>(null);
  const [files, setFiles] = useState<DocumentSummary[]>([]);
  const [turns, setTurns] = useState<TutorTurn[] | null>(null);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [question, setQuestion] = useState("");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [subject, list] = await Promise.all([
      apiGet<DocumentSummary | Course>(base),
      apiGet<TutorTurn[]>(`${base}/tutor`),
    ]);
    if (subject.ok) {
      const data = subject.data;
      setName("documents" in data ? data.title : data.filename);
      setFiles("documents" in data ? data.documents.filter((d) => d.status === "ready") : []);
    }
    if (list.ok) setTurns(list.data);
    else setError(errorText(t, list.code));
  }, [base, t]);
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
    const r = await apiPost<TutorTurn>(`${base}/tutor`, {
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
    const r = await apiDelete(`${base}/tutor`);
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
      {name && <Muted>{name}</Muted>}
      <Title>{t.tutor}</Title>
      <Muted>{wholeCourse ? t.tutorCourseIntro : t.tutorIntro}</Muted>
      {wholeCourse && files.map((f) => <T key={f.id}>{f.filename}</T>)}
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
                <AnswerBlock
                  key={block.id}
                  block={block}
                  lang={turn.language}
                  documentId={wholeCourse ? null : id}
                  files={files}
                />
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
  files,
}: {
  block: TutorBlock;
  lang: Lang;
  /** null for a whole course: each citation then names its own PDF. */
  documentId: string | null;
  files: DocumentSummary[];
}) {
  const rtl = lang === "ar";
  const { t } = useSession();
  const fromCourse = block.origin === "document";
  const cited = fromCourse ? block.citations : [];
  // Page numbers repeat from one PDF to the next: group the pages by PDF first.
  const targets = [...new Set(cited.map((c) => documentId ?? c.document_id))].flatMap((pdf) => {
    if (!pdf) return [];
    const file = documentId ? null : (files.find((f) => f.id === pdf)?.filename ?? null);
    const own = documentId ? cited : cited.filter((c) => c.document_id === pdf);
    return pageTargets(own).map((target) => ({ ...target, pdf, file }));
  });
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
        {targets.map(({ page, bbox, pdf, file }) => (
          <Pill
            key={`${pdf}-${page}`}
            label={
              file ? fill(t.pageIn, { file: shortFileName(file), n: page }) : fill(t.page, { n: page })
            }
            tone="page"
            accessibilityLabel={
              file ? fill(t.pageInLink, { file, n: page }) : fill(t.pageLink, { n: page })
            }
            onPress={() =>
              router.push({
                pathname: "/pdf/[id]",
                params: { id: pdf, page: String(page), ...(bbox ? { bbox: bbox.join(",") } : {}) },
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
