"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ExternalLink,
  FileText,
  MessageCircleQuestion,
  Pencil,
  RotateCcw,
  Trash2,
} from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiDelete, apiPatch, apiPost } from "@/lib/api";
import { isProcessing, type Course, type DocumentDetail } from "@/lib/library";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import { DocStatus, errorLabel } from "./doc-status";
import { MetaLine } from "./meta-line";
import { UploadZone } from "./upload-zone";
import { usePoll } from "./use-poll";

/** One course: rename, its PDFs with live status, add / retry / delete. */
export function CourseDetail({
  labels,
  tutorLabel,
  locale,
  initial,
}: {
  labels: Dictionary["library"];
  tutorLabel: string;
  locale: LanguageCode;
  initial: Course;
}) {
  const router = useRouter();
  const [course, setCourse] = usePoll<Course>(`/courses/${initial.id}`, initial, (c) =>
    c.documents.some(isProcessing),
  );
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dateFmt = new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeZone: "UTC",
  });

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const result = await apiPatch<Course>(`/courses/${course.id}`, {
      title: String(form.get("title") ?? "").trim(),
      subject: String(form.get("subject") ?? "").trim(),
    });
    if (!result.ok) return setError(errorLabel(labels, result.code));
    setCourse(result.data);
    setEditing(false);
    setError(null);
  }

  async function removeCourse() {
    if (!window.confirm(format(labels.deleteCourseConfirm, { title: course.title }))) return;
    const result = await apiDelete(`/courses/${course.id}`);
    if (!result.ok) return setError(errorLabel(labels, result.code));
    router.replace(`/${locale}/courses`);
    router.refresh();
  }

  async function removeDocument(id: string, name: string) {
    if (!window.confirm(format(labels.deleteDocumentConfirm, { name }))) return;
    const result = await apiDelete(`/documents/${id}`);
    if (!result.ok) return setError(errorLabel(labels, result.code));
    setCourse({
      ...course,
      documents: course.documents.filter((d) => d.id !== id),
    });
  }

  async function retry(id: string) {
    const result = await apiPost<DocumentDetail>(`/documents/${id}/retry`);
    if (!result.ok) return setError(errorLabel(labels, result.code));
    setCourse({
      ...course,
      documents: course.documents.map((d) =>
        d.id === id ? { ...d, status: result.data.status, job: result.data.job } : d,
      ),
    });
  }

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-4">
        {editing ? (
          <form onSubmit={save} className="flex max-w-xl flex-col gap-4">
            <div className="flex flex-col gap-2">
              <Label htmlFor="course-title">{labels.titleLabel}</Label>
              <Input
                id="course-title"
                name="title"
                defaultValue={course.title}
                required
                maxLength={200}
                dir="auto"
                className="h-11 rounded-xl bg-card"
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="course-subject">{labels.subjectLabel}</Label>
              <Input
                id="course-subject"
                name="subject"
                defaultValue={course.subject ?? ""}
                maxLength={120}
                dir="auto"
                placeholder={labels.subjectPlaceholder}
                className="h-11 rounded-xl bg-card"
              />
            </div>
            <div className="flex gap-2">
              <Button type="submit">{labels.save}</Button>
              <Button type="button" variant="ghost" onClick={() => setEditing(false)}>
                {labels.cancel}
              </Button>
            </div>
          </form>
        ) : (
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0">
              <h1 dir="auto" className="text-3xl font-semibold tracking-tight text-balance">
                {course.title}
              </h1>
              {course.subject && (
                <p dir="auto" className="mt-1 text-muted-foreground">
                  {course.subject}
                </p>
              )}
            </div>
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => setEditing(true)}>
                <Pencil aria-hidden="true" />
                {labels.rename}
              </Button>
              <Button variant="ghost" className="text-destructive" onClick={removeCourse}>
                <Trash2 aria-hidden="true" />
                {labels.deleteCourse}
              </Button>
            </div>
          </div>
        )}
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </header>

      {course.documents.filter((d) => d.status === "ready").length > 1 && (
        <Link
          href={`/${locale}/tutor/course/${course.id}`}
          className={cn(buttonVariants({ variant: "outline" }), "w-fit")}
        >
          <MessageCircleQuestion aria-hidden="true" />
          {tutorLabel}
        </Link>
      )}

      {course.documents.length === 0 ? (
        <p className="text-muted-foreground">{labels.emptyCourse}</p>
      ) : (
        <ul className="divide-y rounded-xl border bg-card">
          {course.documents.map((doc) => (
            <li
              key={doc.id}
              className="flex flex-wrap items-center gap-x-4 gap-y-3 px-4 py-4 sm:px-5"
            >
              <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-secondary text-secondary-foreground">
                <FileText className="size-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p dir="auto" className="truncate font-medium">
                  {doc.filename}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  <MetaLine
                    locale={locale}
                    parts={[
                      doc.page_count !== null && format(labels.pages, { n: doc.page_count }),
                      format(labels.importedOn, { date: dateFmt.format(new Date(doc.created_at)) }),
                    ]}
                  />
                </p>
              </div>
              <DocStatus labels={labels} status={doc.status} job={doc.job} align="end" />
              <div className="flex w-full flex-wrap gap-1 ps-14 sm:w-auto sm:ps-0">
                <Link
                  href={`/${locale}/documents/${doc.id}`}
                  className={cn(buttonVariants({ variant: "ghost", size: "sm" }))}
                >
                  {labels.openText}
                </Link>
                <a
                  href={`/api/v1/documents/${doc.id}/file`}
                  target="_blank"
                  rel="noopener"
                  className={cn(buttonVariants({ variant: "ghost", size: "sm" }))}
                >
                  <ExternalLink aria-hidden="true" />
                  {labels.openPdf}
                </a>
                {doc.status === "failed" && (
                  <Button variant="ghost" size="sm" onClick={() => retry(doc.id)}>
                    <RotateCcw aria-hidden="true" />
                    {labels.retry}
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-destructive"
                  onClick={() => removeDocument(doc.id, doc.filename)}
                  aria-label={`${labels.deleteDocument} ${doc.filename}`}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <section className="max-w-xl">
        <UploadZone
          labels={labels}
          locale={locale}
          courseId={course.id}
          variant="zone"
          buttonLabel={labels.addPdf}
        />
      </section>
    </div>
  );
}
