import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, FileText, MessageCircleQuestion } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { Course } from "@/lib/library";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.tutor.title} · ${dict.meta.title}` };
}

export default async function TutorPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="tutor">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.tutor.title}</h1>
          <p className="mt-2 max-w-[70ch] text-muted-foreground">{dict.tutor.listIntro}</p>
        </header>
        <Documents dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

/** Every analysed PDF, grouped by course: the tutor answers about one PDF at a time. */
async function Documents({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const t = dict.tutor;
  const courses = (await serverGet<Course[]>("/courses", locale)) ?? [];
  const ready = courses
    .map((c) => ({ ...c, documents: c.documents.filter((d) => d.status === "ready") }))
    .filter((c) => c.documents.length > 0);

  if (ready.length === 0) {
    return (
      <section className="flex max-w-2xl flex-col items-start gap-3">
        <MessageCircleQuestion className="size-6 text-primary" aria-hidden="true" />
        <h2 className="text-xl font-semibold">{t.emptyTitle}</h2>
        <p className="text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${locale}/courses`} className={cn(buttonVariants(), "mt-2")}>
          {t.emptyAction}
        </Link>
      </section>
    );
  }

  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold">{t.pickCourse}</h2>
      <ul className="flex flex-col divide-y rounded-xl border bg-card">
        {ready.flatMap((course) =>
          course.documents.map((doc) => (
            <li key={doc.id}>
              <Link
                href={`/${locale}/tutor/${doc.id}`}
                className="flex items-center gap-4 px-5 py-4 hover:bg-muted/40"
              >
                <FileText className="size-5 shrink-0 text-primary" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p dir="auto" className="truncate font-medium">
                    {course.title}
                  </p>
                  <p dir="auto" className="truncate text-sm text-muted-foreground">
                    {doc.filename}
                  </p>
                </div>
                <ChevronRight
                  className="size-4 shrink-0 text-muted-foreground rtl:rotate-180"
                  aria-hidden="true"
                />
              </Link>
            </li>
          )),
        )}
      </ul>
    </section>
  );
}
