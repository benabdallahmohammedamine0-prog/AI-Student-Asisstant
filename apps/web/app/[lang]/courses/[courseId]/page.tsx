import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { Course } from "@/lib/library";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { CourseDetail } from "@/components/library/course-detail";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.library.coursesTitle} · ${dict.meta.title}` };
}

export default async function CoursePage({ params }: PageProps<"/[lang]/courses/[courseId]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="courses">
      <PageBody>
        <Link
          href={`/${locale}/courses`}
          className="flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
          {dict.library.coursesTitle}
        </Link>
        <Detail dict={dict} locale={locale} params={params} />
      </PageBody>
    </SignedInShell>
  );
}

async function Detail({
  dict,
  locale,
  params,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  params: Promise<{ courseId: string }>;
}) {
  const { courseId } = await params;
  const course = await serverGet<Course>(`/courses/${encodeURIComponent(courseId)}`, locale);
  if (!course) return <p className="text-muted-foreground">{dict.library.courseNotFound}</p>;
  return (
    <CourseDetail
      labels={dict.library}
      tutorLabel={dict.tutor.openCourseTutor}
      locale={locale}
      initial={course}
    />
  );
}
