import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { Course } from "@/lib/library";
import type { TutorTurn } from "@/lib/tutor";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { TutorChat } from "@/components/tutor/tutor-chat";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.tutor.title} · ${dict.meta.title}` };
}

export default async function TutorCoursePage({
  params,
}: PageProps<"/[lang]/tutor/course/[courseId]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="tutor">
      <PageBody wide>
        <Chat dict={dict} locale={locale} params={params} />
      </PageBody>
    </SignedInShell>
  );
}

async function Chat({
  dict,
  locale,
  params,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  params: Promise<{ courseId: string }>;
}) {
  const id = encodeURIComponent((await params).courseId);
  const [course, turns] = await Promise.all([
    serverGet<Course>(`/courses/${id}`, locale),
    serverGet<TutorTurn[]>(`/courses/${id}/tutor`, locale),
  ]);
  if (!course) return <p className="text-muted-foreground">{dict.library.courseNotFound}</p>;
  const files = course.documents
    .filter((d) => d.status === "ready")
    .map(({ id, filename }) => ({ id, filename }));
  return (
    <TutorChat
      dict={dict}
      locale={locale}
      scope={{ kind: "courses", id: course.id }}
      title={course.title}
      files={files}
      initial={turns ?? []}
    />
  );
}
