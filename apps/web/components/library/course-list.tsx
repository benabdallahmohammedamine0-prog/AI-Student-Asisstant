"use client";

import { useState } from "react";
import Link from "next/link";
import { FileText, Search } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { courseStatus, type Course } from "@/lib/library";
import { Input } from "@/components/ui/input";
import { DocStatus } from "./doc-status";
import { MetaLine } from "./meta-line";
import { usePoll } from "./use-poll";

/** Courses as rows: scannable, status where the eye ends. Refreshes while a PDF is analysed. */
export function CourseList({
  labels,
  locale,
  initial,
  searchable = false,
  limit,
}: {
  labels: Dictionary["library"];
  locale: LanguageCode;
  initial: Course[];
  searchable?: boolean;
  limit?: number;
}) {
  const [courses] = usePoll<Course[]>("/courses", initial, (list) =>
    list.some((c) => courseStatus(c) === "processing"),
  );
  const [query, setQuery] = useState("");
  const dateFmt = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });

  const needle = query.trim().toLocaleLowerCase(locale);
  const shown = courses
    .filter(
      (c) =>
        !needle ||
        c.title.toLocaleLowerCase(locale).includes(needle) ||
        (c.subject ?? "").toLocaleLowerCase(locale).includes(needle),
    )
    .slice(0, limit);

  return (
    <div className="flex flex-col gap-4">
      {searchable && (
        <div className="relative max-w-sm">
          <Search
            className="pointer-events-none absolute inset-y-0 start-3 my-auto size-4 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={labels.search}
            aria-label={labels.search}
            className="h-11 rounded-xl bg-card ps-9"
          />
        </div>
      )}

      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">{format(labels.noMatch, { q: query })}</p>
      ) : (
        <ul className="divide-y rounded-xl border bg-card">
          {shown.map((course) => {
            const latest = course.documents[0];
            const status = courseStatus(course);
            const pages = course.documents.reduce((n, d) => n + (d.page_count ?? 0), 0);
            return (
              <li
                key={course.id}
                className="relative flex flex-wrap items-center gap-x-4 gap-y-3 px-4 py-4 sm:px-5"
              >
                <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-secondary text-secondary-foreground">
                  <FileText className="size-5" aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/${locale}/courses/${course.id}`}
                    dir="auto"
                    className="block truncate font-medium after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:rounded-xl focus-visible:after:ring-3 focus-visible:after:ring-ring/50"
                  >
                    {course.title}
                  </Link>
                  <p className="mt-0.5 text-sm text-muted-foreground">
                    <MetaLine
                      locale={locale}
                      parts={[
                        course.subject,
                        format(labels.pdfCount, { n: course.documents.length }),
                        format(labels.pages, { n: pages }),
                        format(labels.importedOn, {
                          date: dateFmt.format(new Date(course.updated_at)),
                        }),
                      ]}
                    />
                  </p>
                </div>
                <div className="ps-14 sm:ps-0">
                  <DocStatus
                    labels={labels}
                    status={status}
                    job={
                      status === "processing"
                        ? (course.documents.find((d) => d.status === "processing")?.job ?? null)
                        : (latest?.job ?? null)
                    }
                    align="end"
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
