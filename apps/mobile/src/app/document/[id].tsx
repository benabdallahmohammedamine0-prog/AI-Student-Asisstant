import { Stack, router, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, Switch, View } from "react-native";
import { colors } from "@/constants/theme";
import { Button, Card, Choice, ErrorText, Loading, Muted, Pill, Screen, T } from "@/components/ui";
import { errorText, fill, LANGUAGE_NAMES } from "@/i18n/strings";
import { apiGet, apiPost } from "@/lib/api";
import { useSession } from "@/lib/session";
import {
  type AIStatus,
  type DocumentSummary,
  LANGS,
  type Lang,
  type Length,
  type Level,
  type SummaryDetail,
  type SummaryItem,
} from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

/** A PDF: its analysis progress, its summaries, and "New summary". */
export default function DocumentScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, user } = useSession();
  const [doc, setDoc] = useState<DocumentSummary | null>(null);
  const [summaries, setSummaries] = useState<SummaryItem[]>([]);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [language, setLanguage] = useState<Lang>(user?.summary_language ?? "fr");
  const [level, setLevel] = useState<Level>("normal");
  const [length, setLength] = useState<Length>("medium");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [d, s] = await Promise.all([
      apiGet<DocumentSummary>(`/documents/${id}`),
      apiGet<SummaryItem[]>(`/documents/${id}/summaries`),
    ]);
    if (d.ok) setDoc(d.data);
    else setError(errorText(t, d.code));
    if (s.ok) setSummaries(s.data);
  }, [id, t]);

  useLoad(load);
  useEffect(() => {
    void apiGet<AIStatus>("/ai/status").then((r) => r.ok && setStatus(r.data));
  }, []);
  usePoll(doc?.status === "processing" || doc?.status === "uploaded", load);

  async function generate() {
    setBusy(true);
    setError(null);
    const r = await apiPost<SummaryDetail>(`/documents/${id}/summaries`, {
      language,
      level,
      length,
      accept_data_use: consent,
    });
    setBusy(false);
    if (r.ok) router.push({ pathname: "/summary/[id]", params: { id: r.data.id } });
    else setError(errorText(t, r.code));
  }

  const needsConsent = !!status?.may_use_data;
  return (
    <Screen>
      <Stack.Screen options={{ title: doc?.filename ?? "" }} />
      {!doc && !error && <Loading label={t.loading} />}
      {doc && (
        <View style={{ flexDirection: "row", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <Pill label={t.status[doc.status]} tone={doc.status === "ready" ? "course" : "neutral"} />
          {doc.page_count ? <Muted>{fill(t.pages, { n: doc.page_count })}</Muted> : null}
          {doc.job && doc.status === "processing" ? <Muted>{doc.job.progress} %</Muted> : null}
        </View>
      )}

      {doc?.status === "ready" && (
        <>
          <Button
            variant="outline"
            label={t.openPdf}
            onPress={() => router.push({ pathname: "/pdf/[id]", params: { id: doc.id } })}
          />
          <Button
            variant="outline"
            label={t.askTutor}
            onPress={() => router.push({ pathname: "/tutor/[id]", params: { id: doc.id } })}
          />
        </>
      )}

      <T style={{ fontSize: 20, fontWeight: "600", marginTop: 8 }}>{t.summaries}</T>
      {summaries.length === 0 && doc && <Muted>{t.noSummaries}</Muted>}
      {summaries.map((s) => (
        <Pressable
          key={s.id}
          accessibilityRole="link"
          onPress={() => router.push({ pathname: "/summary/[id]", params: { id: s.id } })}
        >
          <Card>
            <T style={{ fontWeight: "600" }}>{s.title || t.generating}</T>
            <Muted>
              {LANGUAGE_NAMES[s.language]} · {t.levels[s.level]} · {t.lengths[s.length]}
            </Muted>
          </Card>
        </Pressable>
      ))}

      <Card style={{ marginTop: 8, gap: 12 }}>
        <T style={{ fontSize: 18, fontWeight: "600" }}>{t.newSummary}</T>
        {doc && doc.status !== "ready" ? (
          <Muted>{t.waitDocument}</Muted>
        ) : (
          <>
            <Muted>{t.summaryLanguage}</Muted>
            <Choice<Lang>
              options={LANGS.map((l) => ({ value: l, label: LANGUAGE_NAMES[l] }))}
              value={language}
              onChange={setLanguage}
            />
            <Muted>{t.level}</Muted>
            <Choice<Level>
              options={(["very_simple", "normal", "detailed"] as const).map((v) => ({
                value: v,
                label: t.levels[v],
              }))}
              value={level}
              onChange={setLevel}
            />
            <Muted>{t.length}</Muted>
            <Choice<Length>
              options={(["short", "medium", "complete"] as const).map((v) => ({
                value: v,
                label: t.lengths[v],
              }))}
              value={length}
              onChange={setLength}
            />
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
            {error && <ErrorText>{error}</ErrorText>}
            <Button
              label={t.generate}
              onPress={generate}
              busy={busy}
              disabled={!status || (needsConsent && !consent)}
            />
            {status && (
              <Muted>{fill(t.quota, { used: status.used_today, limit: status.daily_limit })}</Muted>
            )}
          </>
        )}
      </Card>
    </Screen>
  );
}
