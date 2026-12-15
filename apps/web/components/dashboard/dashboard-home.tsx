import Link from "next/link";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import type { Course } from "@/lib/library";
import { CourseList } from "@/components/library/course-list";
import { UploadZone } from "@/components/library/upload-zone";
import { ToolList } from "./tool-list";

/** The real dashboard of a signed-in student: real courses, or the first-upload invitation. */
export function DashboardHome({
  dict,
  locale,
  name,
  courses,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  name: string;
  courses: Course[];
}) {
  const empty = courses.length === 0;
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-4 py-8 sm:px-8 sm:py-10">
      <header className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-2xl">
          <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-[2.5rem] sm:leading-[1.1]">
            {format(dict.hero.greeting, { name })}
          </h1>
          <p className="mt-3 max-w-[60ch] text-base leading-relaxed text-muted-foreground">
            {dict.hero.subtitle}
          </p>
        </div>
        {!empty && (
          <div className="shrink-0">
            <UploadZone labels={dict.library} locale={locale} buttonLabel={dict.hero.upload} />
          </div>
        )}
      </header>

      {empty ? (
        <section aria-labelledby="empty-title" className="flex max-w-3xl flex-col gap-5">
          <div>
            <h2 id="empty-title" className="text-xl font-semibold tracking-tight">
              {dict.empty.title}
            </h2>
            <p className="mt-2 leading-relaxed text-muted-foreground">{dict.empty.body}</p>
          </div>
          <UploadZone
            labels={dict.library}
            locale={locale}
            variant="zone"
            buttonLabel={dict.hero.upload}
          />
          <p className="text-sm text-muted-foreground">{dict.hero.supported}</p>
          <Link
            href={`/${locale}/preview`}
            className="w-fit text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            {dict.home.previewLink}
          </Link>
        </section>
      ) : (
        <section aria-labelledby="recent-title" className="flex flex-col gap-4">
          <div className="flex items-baseline justify-between gap-4">
            <h2 id="recent-title" className="text-lg font-semibold tracking-tight">
              {dict.library.recentTitle}
            </h2>
            <Link
              href={`/${locale}/courses`}
              className="text-sm font-medium text-primary underline-offset-4 hover:underline"
            >
              {dict.library.viewAll}
            </Link>
          </div>
          <CourseList labels={dict.library} locale={locale} initial={courses} limit={5} />
        </section>
      )}

      <ToolList dict={dict} locale={locale} className="lg:grid-cols-3" />
    </div>
  );
}
