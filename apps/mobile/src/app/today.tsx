import { Stack, router } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable } from "react-native";
import { CardDeck } from "@/components/card-deck";
import { ContentText, ErrorText, Loading, Muted, Screen, T } from "@/components/ui";
import { colors } from "@/constants/theme";
import { errorText, fill } from "@/i18n/strings";
import { apiGet } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { DueCard, DueOut } from "@/lib/types";
import { useLoad } from "@/lib/use-poll";

/** Today's review: the flashcards due now, from every course (FSRS, ADR 0018). */
export default function TodayScreen() {
  const { t } = useSession();
  const [due, setDue] = useState<DueOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    // Loaded once: answering a card must not reshuffle the session under the student.
    if (due) return;
    const r = await apiGet<DueOut>("/revision/due");
    if (r.ok) setDue(r.data);
    else setError(errorText(t, r.code));
  }, [due, t]);
  useLoad(load);

  const more = due ? due.total - due.cards.length : 0;
  return (
    <Screen>
      <Stack.Screen options={{ title: t.todayTitle }} />
      <Muted>{t.todayIntro}</Muted>
      {error && <ErrorText>{error}</ErrorText>}
      {!due && !error && <Loading label={t.loading} />}
      {due && (
        <CardDeck<DueCard>
          cards={due.cards}
          showAllMode={false}
          onChange={(card) =>
            setDue((d) => d && { ...d, cards: d.cards.map((c) => (c.id === card.id ? card : c)) })
          }
          context={(card) => (
            <Pressable
              accessibilityRole="link"
              onPress={() => router.push({ pathname: "/summary/[id]", params: { id: card.summary_id } })}
            >
              <ContentText lang={card.language} style={{ color: colors.primary }}>
                {fill(t.cardCourse, { title: card.summary_title })}
              </ContentText>
            </Pressable>
          )}
        />
      )}
      {more > 0 && <T>{fill(t.todayMore, { n: more })}</T>}
      {due?.personal_schedule && <Muted>{t.schedulePersonal}</Muted>}
      {due && !due.personal_schedule && due.reviews_until_personal > 0 && (
        <Muted>{fill(t.scheduleAverage, { n: due.reviews_until_personal })}</Muted>
      )}
    </Screen>
  );
}
