import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { Course } from "@/lib/library";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { CourseList } from "@/components/library/course-list";
import { UploadZone } from "@/components/library/upload-zone";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.library.coursesTitle} · ${dict.meta.title}` };
}

export default async function CoursesPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="courses">
      <PageBody>
        <header className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-3xl font-semibold tracking-tight">{dict.library.coursesTitle}</h1>
            <p className="mt-2 text-muted-foreground">{dict.library.coursesSubtitle}</p>
          </div>
          <UploadZone labels={dict.library} locale={locale} />
        </header>
        <Courses dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

async function Courses({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const courses = (await serverGet<Course[]>("/courses", locale)) ?? [];
  if (courses.length === 0) {
    return (
      <section className="flex max-w-3xl flex-col gap-4">
        <h2 className="text-xl font-semibold">{dict.empty.title}</h2>
        <p className="text-muted-foreground">{dict.empty.body}</p>
        <UploadZone labels={dict.library} locale={locale} variant="zone" />
      </section>
    );
  }
  return <CourseList labels={dict.library} locale={locale} initial={courses} searchable />;
}
