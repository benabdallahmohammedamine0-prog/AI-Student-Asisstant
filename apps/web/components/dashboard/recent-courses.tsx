import { CircleAlert, CircleCheck, FileText, LoaderCircle, Upload } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { cn } from "@/lib/utils";
import type { PreviewCourse } from "@/lib/preview/sample-data";

const STATUS_STYLE = {
  ready: { icon: CircleCheck, className: "text-success" },
  processing: { icon: LoaderCircle, className: "text-primary" },
  failed: { icon: CircleAlert, className: "text-destructive" },
  uploaded: { icon: Upload, className: "text-muted-foreground" },
} as const;

/** Courses as rows, not cards: scannable, and status sits where the eye ends. */
export function RecentCourses({
  dict,
  locale,
  courses,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  courses: PreviewCourse[];
}) {
  const dateFmt = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });
  const languageNames = new Intl.DisplayNames([locale], { type: "language" });

  return (
    <section aria-labelledby="recent-title">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="recent-title" className="text-lg font-semibold tracking-tight">
          {dict.recent.title}
        </h2>
        <span className="text-sm text-muted-foreground">{dict.recent.viewAll}</span>
      </div>

      <ul className="mt-4 divide-y rounded-xl border bg-card">
        {courses.map((course) => {
          const status = STATUS_STYLE[course.status];
          const StatusIcon = status.icon;
          return (
            <li
              key={course.id}
              className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-4 sm:px-5"
            >
              <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-secondary text-secondary-foreground">
                <FileText className="size-5" aria-hidden="true" />
              </span>

              <div className="min-w-0 flex-1">
                <p dir="auto" className="truncate font-medium">
                  {course.title}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  {course.subject}
                  <span aria-hidden="true">, </span>
                  {format(dict.recent.pages, { n: course.pages })}
                  <span aria-hidden="true">, </span>
                  {format(dict.recent.summaryIn, {
                    lang: languageNames.of(course.summaryLanguage) ?? course.summaryLanguage,
                  })}
                </p>
              </div>

              <div className="flex w-full items-center justify-between gap-4 ps-14 sm:w-auto sm:ps-0">
                <div className="flex min-w-36 flex-col items-start gap-1.5 sm:items-end">
                  <span
                    className={cn(
                      "inline-flex items-center gap-1.5 text-sm font-medium",
                      status.className,
                    )}
                  >
                    <StatusIcon className="size-4" aria-hidden="true" />
                    {dict.recent.status[course.status]}
                    {course.status === "processing" && course.progress !== undefined && (
                      <span className="tabular-nums">{course.progress} %</span>
                    )}
                  </span>
                  {course.status === "processing" && course.progress !== undefined ? (
                    <span
                      className="h-1 w-32 overflow-hidden rounded-full bg-muted"
                      aria-hidden="true"
                    >
                      <span
                        className="block h-full rounded-full bg-primary"
                        style={{ width: `${course.progress}%` }}
                      />
                    </span>
                  ) : (
                    <span className="text-xs text-muted-foreground">
                      {format(dict.recent.updated, {
                        date: dateFmt.format(new Date(course.updatedAt)),
                      })}
                    </span>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
