import * as DocumentPicker from "expo-document-picker";
import { Link, Stack, router } from "expo-router";
import { useCallback, useState } from "react";
import { Platform, Pressable, View } from "react-native";
import { Button, Card, ErrorText, Loading, Muted, Screen, T } from "@/components/ui";
import { colors } from "@/constants/theme";
import { errorText, fill } from "@/i18n/strings";
import { api, apiGet } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { Course, DocumentSummary, DueOut } from "@/lib/types";
import { useLoad, usePoll } from "@/lib/use-poll";

const MAX_MB = 50;

/** Courses, newest first, and "Import a PDF" (same checks as the web: PDF, 50 MB). */
export default function CoursesScreen() {
  const { t } = useSession();
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [due, setDue] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [r, today] = await Promise.all([apiGet<Course[]>("/courses"), apiGet<DueOut>("/revision/due")]);
    if (r.ok) setCourses(r.data);
    else setError(errorText(t, r.code));
    if (today.ok) setDue(today.data.total);
  }, [t]);

  useLoad(load);
  const processing = !!courses?.some((c) =>
    c.documents.some((d) => d.status === "processing" || d.status === "uploaded"),
  );
  usePoll(processing, load);

  async function upload() {
    setError(null);
    const picked = await DocumentPicker.getDocumentAsync({
      type: "application/pdf",
      copyToCacheDirectory: true,
    });
    if (picked.canceled) return;
    const file = picked.assets[0];
    if (file.size && file.size > MAX_MB * 1024 * 1024) {
      setError(t.errors.file_too_large);
      return;
    }
    const form = new FormData();
    if (Platform.OS === "web" && file.file) form.append("file", file.file, file.name);
    // React Native's FormData takes a {uri, name, type} object for a local file.
    else form.append("file", { uri: file.uri, name: file.name, type: "application/pdf" } as unknown as Blob);
    setBusy(true);
    const r = await api<DocumentSummary & { course_id: string }>("POST", "/documents", form);
    setBusy(false);
    if (r.ok) router.push({ pathname: "/document/[id]", params: { id: r.data.id } });
    else setError(errorText(t, r.code));
  }

  return (
    <Screen>
      <Stack.Screen
        options={{
          headerRight: () => (
            <Link href="/settings" accessibilityLabel={t.settings}>
              <T style={{ color: colors.primary, fontWeight: "600" }}>{t.settings}</T>
            </Link>
          ),
        }}
      />
      {due > 0 && (
        <Pressable accessibilityRole="link" onPress={() => router.push("/today")}>
          <Card>
            <T style={{ fontWeight: "600" }}>{t.todayTitle}</T>
            <Muted>{fill(t.todayBanner, { n: due })}</Muted>
          </Card>
        </Pressable>
      )}
      <Button label={busy ? t.uploading : t.upload} onPress={upload} busy={busy} />
      {error && <ErrorText>{error}</ErrorText>}
      {courses === null && !error && <Loading label={t.loading} />}
      {courses?.length === 0 && <Muted>{t.noCourses}</Muted>}
      {courses?.map((course) => (
        <Pressable
          key={course.id}
          accessibilityRole="link"
          onPress={() => router.push({ pathname: "/course/[id]", params: { id: course.id } })}
        >
          <Card>
            <T style={{ fontWeight: "600" }}>{course.title}</T>
            <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
              <Muted>{fill(t.pdfCount, { n: course.documents.length })}</Muted>
              {course.documents.some((d) => d.status !== "ready") && (
                <Muted>
                  · {t.status[course.documents.find((d) => d.status !== "ready")!.status]}
                </Muted>
              )}
            </View>
          </Card>
        </Pressable>
      ))}
    </Screen>
  );
}
