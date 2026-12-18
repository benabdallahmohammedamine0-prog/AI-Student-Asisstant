import { Stack, router, useLocalSearchParams } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable } from "react-native";
import { Button, Card, ErrorText, Loading, Muted, Pill, Screen, T } from "@/components/ui";
import { errorText, fill } from "@/i18n/strings";
import { apiGet } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { Course } from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

export default function CourseScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t } = useSession();
  const [course, setCourse] = useState<Course | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const r = await apiGet<Course>(`/courses/${id}`);
    if (r.ok) setCourse(r.data);
    else setError(errorText(t, r.code));
  }, [id, t]);
  useLoad(load);
  usePoll(!!course?.documents.some((d) => d.status === "processing" || d.status === "uploaded"), load);

  return (
    <Screen>
      <Stack.Screen options={{ title: course?.title ?? "" }} />
      {error && <ErrorText>{error}</ErrorText>}
      {!course && !error && <Loading label={t.loading} />}
      {course && course.documents.filter((d) => d.status === "ready").length > 1 && (
        <Button
          variant="outline"
          label={t.askCourseTutor}
          onPress={() =>
            router.push({ pathname: "/tutor/[id]", params: { id: course.id, scope: "course" } })
          }
        />
      )}
      {course?.documents.map((doc) => (
        <Pressable
          key={doc.id}
          accessibilityRole="link"
          onPress={() => router.push({ pathname: "/document/[id]", params: { id: doc.id } })}
        >
          <Card>
            <T style={{ fontWeight: "600" }}>{doc.filename}</T>
            <Pill label={t.status[doc.status]} tone={doc.status === "ready" ? "course" : "neutral"} />
            {doc.page_count ? <Muted>{fill(t.pages, { n: doc.page_count })}</Muted> : null}
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
