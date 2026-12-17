import * as WebBrowser from "expo-web-browser";
import { Stack, router, useLocalSearchParams } from "expo-router";
import { useCallback, useState } from "react";
import { StyleSheet, View } from "react-native";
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
import { apiGet, apiPost } from "@/lib/api";
import { WEB_URL } from "@/lib/config";
import { useSession } from "@/lib/session";
import { type Lang, pageTargets, type SummaryBlock, type SummaryDetail } from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

/**
 * A summary in reading mode: every "from the course" block shows its pages. The PDF
 * viewer with highlighted passages stays on the website for now (link at the bottom).
 */
export default function SummaryScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, lang } = useSession();
  const [summary, setSummary] = useState<SummaryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const r = await apiGet<SummaryDetail>(`/summaries/${id}`);
    if (r.ok) setSummary(r.data);
    else setError(errorText(t, r.code));
  }, [id, t]);
  useLoad(load);
  const generating = summary?.status === "pending" || summary?.status === "running";
  usePoll(generating, load);

  async function retry() {
    const r = await apiPost<SummaryDetail>(`/summaries/${id}/retry`);
    if (r.ok) setSummary(r.data);
    else setError(errorText(t, r.code));
  }

  const content = summary?.content;
  return (
    <Screen>
      <Stack.Screen options={{ title: "" }} />
      {!summary && !error && <Loading label={t.loading} />}
      {error && <ErrorText>{error}</ErrorText>}
      {summary && (
        <>
          <Title>{content?.title || t.generating}</Title>
          {summary.is_mock && (
            <T style={styles.mock}>{t.mock}</T>
          )}
          {generating && <Loading label={t.generating} />}
          {summary.status === "failed" && (
            <Card>
              <ErrorText>{errorText(t, summary.error_code)}</ErrorText>
              <Button variant="outline" label={t.retry} onPress={retry} />
            </Card>
          )}
          {summary.status === "done" && (
            <Button
              label={t.revise}
              onPress={() => router.push({ pathname: "/revise/[id]", params: { id: summary.id } })}
            />
          )}
          {content?.sections?.map((section) => (
            <View key={section.key} style={{ gap: 10, marginTop: 8 }}>
              <T style={styles.section}>{section.title}</T>
              {section.blocks.map((block) => (
                <BlockView
                  key={block.id}
                  block={block}
                  lang={summary.language}
                  documentId={summary.document_id}
                />
              ))}
            </View>
          ))}
          {!!content?.gaps?.length && (
            <View style={{ gap: 6, marginTop: 8 }}>
              <T style={styles.section}>{t.gaps}</T>
              {content.gaps.map((g, i) => (
                <Muted key={i}>
                  {g.page ? `${fill(t.page, { n: g.page })} — ` : ""}
                  {g.note}
                </Muted>
              ))}
            </View>
          )}
          {summary.status === "done" && (
            <Button
              variant="ghost"
              label={t.openOnWeb}
              onPress={() => void WebBrowser.openBrowserAsync(`${WEB_URL}/${lang}/summaries/${summary.id}`)}
            />
          )}
        </>
      )}
    </Screen>
  );
}

function BlockView({
  block,
  lang,
  documentId,
}: {
  block: SummaryBlock;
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
        fromCourse && block.type === "key_point" && [styles.keyPoint, rtl ? { paddingLeft: 8 } : { paddingRight: 8 }],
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
      {block.type === "formula" ? (
        <T style={styles.formula}>{block.text}</T>
      ) : block.text ? (
        <ContentText lang={lang}>
          {block.term ? <T style={{ fontWeight: "700" }}>{block.term} : </T> : null}
          {block.text}
        </ContentText>
      ) : null}
      {block.items?.map((item, i) => (
        <ContentText key={i} lang={lang}>
          • {item}
        </ContentText>
      ))}
      {block.rows?.map((row, i) => (
        <ContentText key={i} lang={lang} style={i === 0 ? { fontWeight: "700" } : undefined}>
          {row.join("  |  ")}
        </ContentText>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  section: { fontSize: 20, fontWeight: "700", color: colors.ink, letterSpacing: -0.3 },
  // Ink rule for "from the course"; its side comes from blockSide (language of the text).
  block: { paddingVertical: 4, gap: 6 },
  // Pencil: thinner grey rule and a light wash (React Native has no one-sided dashes).
  ai: { backgroundColor: colors.aiBg, paddingVertical: 8 },
  // Key point: highlighter wash, like a line marked in the notebook.
  keyPoint: { backgroundColor: colors.highlightSoft, paddingVertical: 8 },
  formula: {
    textAlign: "center",
    fontSize: 17,
    backgroundColor: colors.white,
    padding: 8,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: colors.border,
    writingDirection: "ltr",
  },
  mock: { backgroundColor: colors.warningBg, padding: 12, borderRadius: 8, fontSize: 14 },
});
