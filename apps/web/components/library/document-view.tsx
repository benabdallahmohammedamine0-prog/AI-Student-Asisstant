"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ChevronDown,
  ExternalLink,
  Image as ImageIcon,
  MessageCircleQuestion,
  RotateCcw,
  TriangleAlert,
} from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiGet, apiPost } from "@/lib/api";
import {
  isProcessing,
  type Block,
  type DocumentDetail,
  type Page,
  type PagesResponse,
} from "@/lib/library";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { DocStatus, errorLabel, stageLabel } from "./doc-status";
import { MetaLine } from "./meta-line";
import { usePoll } from "./use-poll";
import { DocumentSearch } from "@/components/summary/document-search";
import { SummaryLauncher } from "@/components/summary/summary-launcher";

const PAGE_BATCH = 50;

/**
 * One PDF: live progress while the worker analyses it, then the AI summary panel,
 * search by meaning, and what the extraction read, page by page.
 */
export function DocumentView({
  dict,
  locale,
  initial,
  initialPages,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  initial: DocumentDetail;
  initialPages: Page[];
}) {
  const labels = dict.library;
  const t = dict.document;
  const [doc, setDoc] = usePoll<DocumentDetail>(`/documents/${initial.id}`, initial, isProcessing);
  const [pages, setPages] = useState<Page[]>(initialPages);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // When the analysis finishes while the page is open, load the first pages.
  useEffect(() => {
    if (doc.status !== "ready" || pages.length > 0) return;
    void apiGet<PagesResponse>(`/documents/${doc.id}/pages?first=1`).then((r) => {
      if (r.ok) setPages(r.data.pages);
    });
  }, [doc.status, doc.id, pages.length]);

  async function more() {
    setLoading(true);
    const first = pages.length + 1;
    const r = await apiGet<PagesResponse>(
      `/documents/${doc.id}/pages?first=${first}&last=${first + PAGE_BATCH - 1}`,
    );
    setLoading(false);
    if (r.ok) setPages([...pages, ...r.data.pages]);
  }

  async function retry() {
    const r = await apiPost<DocumentDetail>(`/documents/${doc.id}/retry`);
    if (r.ok) setDoc(r.data);
    else setError(errorLabel(labels, r.code));
  }

  const languageName = doc.language
    ? new Intl.DisplayNames([locale], { type: "language" }).of(doc.language)
    : null;

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <Link
          href={`/${locale}/courses/${doc.course_id}`}
          dir="auto"
          className="w-fit text-sm text-muted-foreground hover:text-foreground"
        >
          {doc.course_title}
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 dir="auto" className="text-3xl font-semibold tracking-tight break-words">
              {doc.filename}
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              <MetaLine
                locale={locale}
                parts={[
                  doc.page_count !== null && format(labels.pages, { n: doc.page_count }),
                  doc.status === "ready" &&
                    (languageName ? format(t.language, { lang: languageName }) : t.languageUnknown),
                ]}
              />
            </p>
          </div>
          <a
            href={`/api/v1/documents/${doc.id}/file`}
            target="_blank"
            rel="noopener"
            className={cn(buttonVariants({ variant: "outline" }))}
          >
            <ExternalLink aria-hidden="true" />
            {labels.openPdf}
          </a>
        </div>
      </header>

      {isProcessing(doc) && (
        <section
          aria-live="polite"
          className="flex flex-col gap-4 rounded-2xl border bg-card p-6 sm:p-8"
        >
          <h2 className="text-lg font-semibold">{t.processingTitle}</h2>
          <div className="flex flex-col gap-2">
            <div className="flex items-baseline justify-between text-sm">
              <span>{stageLabel(labels, doc.job) ?? labels.status.processing}</span>
              <span className="tabular-nums text-muted-foreground">{doc.job?.progress ?? 0} %</span>
            </div>
            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={doc.job?.progress ?? 0}
              aria-label={t.processingTitle}
              className="h-2 overflow-hidden rounded-full bg-muted"
            >
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-700"
                style={{ width: `${Math.max(doc.job?.progress ?? 0, 3)}%` }}
              />
            </div>
          </div>
          <p className="max-w-[60ch] text-sm text-muted-foreground">{t.processingBody}</p>
        </section>
      )}

      {doc.status === "failed" && (
        <section
          role="alert"
          className="flex flex-col items-start gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 p-6"
        >
          <h2 className="font-semibold text-destructive">{t.failedTitle}</h2>
          <p className="text-sm">{errorLabel(labels, doc.job?.error)}</p>
          <Button variant="outline" onClick={retry}>
            <RotateCcw aria-hidden="true" />
            {labels.retry}
          </Button>
          {error && <p className="text-sm text-destructive">{error}</p>}
        </section>
      )}

      {doc.status === "ready" && (
        <>
          <SummaryLauncher
            dict={dict}
            locale={locale}
            documentId={doc.id}
            documentLanguage={doc.language}
          />
          <Link
            href={`/${locale}/tutor/${doc.id}`}
            className={cn(buttonVariants({ variant: "outline" }), "w-fit")}
          >
            <MessageCircleQuestion aria-hidden="true" />
            {dict.tutor.openTutor}
          </Link>
          <DocumentSearch dict={dict} documentId={doc.id} />
          <div className="flex flex-col gap-3">
            <h2 className="text-lg font-semibold">{t.title}</h2>
            <p className="max-w-[65ch] text-muted-foreground">{t.intro}</p>
            {doc.ocr_pages > 0 && (
              <p className="text-sm text-muted-foreground">{format(t.ocr, { n: doc.ocr_pages })}</p>
            )}
            {doc.unreadable_pages.length > 0 && (
              <div className="flex max-w-2xl gap-3 rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm">
                <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
                <div>
                  <p className="font-medium">
                    {format(t.unreadable, {
                      pages: doc.unreadable_pages.join(", "),
                    })}
                  </p>
                  <p className="mt-1 text-muted-foreground">{t.unreadableHelp}</p>
                </div>
              </div>
            )}
          </div>

          <ol className="flex flex-col gap-6">
            {pages.map((page) => (
              <li key={page.number}>
                <PageCard page={page} t={t} />
              </li>
            ))}
          </ol>

          {doc.page_count !== null && pages.length > 0 && pages.length < doc.page_count && (
            <Button variant="outline" className="self-start" onClick={more} disabled={loading}>
              <ChevronDown aria-hidden="true" />
              {t.morePages}
            </Button>
          )}
        </>
      )}

      {doc.status !== "ready" && !isProcessing(doc) && doc.status !== "failed" && (
        <DocStatus labels={labels} status={doc.status} job={doc.job} />
      )}
    </div>
  );
}

function PageCard({ page, t }: { page: Page; t: Dictionary["document"] }) {
  const blocks = page.blocks.filter((b) => !b.continuation);
  return (
    <article aria-labelledby={`page-${page.number}`} className="rounded-2xl border bg-card">
      <header className="flex items-center gap-2 border-b px-5 py-3">
        <h2 id={`page-${page.number}`} className="text-sm font-medium">
          {format(t.page, { n: page.number })}
        </h2>
        {page.ocr_used && (
          <span className="rounded-md bg-secondary px-1.5 py-0.5 text-xs text-secondary-foreground">
            {t.ocrBadge}
          </span>
        )}
        {page.is_unreadable && (
          <span className="rounded-md bg-warning/15 px-1.5 py-0.5 text-xs text-warning">
            {t.unreadableBadge}
          </span>
        )}
      </header>
      <div className="flex max-w-[75ch] flex-col gap-3 px-5 py-5 leading-relaxed">
        {blocks.length === 0 ? (
          page.text ? (
            <p dir="auto" className="whitespace-pre-line">
              {page.text}
            </p>
          ) : (
            <p className="text-sm text-muted-foreground">{t.noText}</p>
          )
        ) : (
          blocks.map((block, i) => <BlockView key={i} block={block} t={t} />)
        )}
      </div>
    </article>
  );
}

function BlockView({ block, t }: { block: Block; t: Dictionary["document"] }) {
  switch (block.type) {
    case "title":
    case "heading":
      return (
        <h3
          dir="auto"
          className={cn(
            "font-semibold tracking-tight",
            block.type === "title" ? "text-xl" : "text-lg",
            "mt-2 first:mt-0",
          )}
        >
          {block.text}
        </h3>
      );
    case "list_item":
      return (
        <p
          dir="auto"
          className="ps-5 relative before:absolute before:start-1 before:content-['•'] before:text-muted-foreground"
        >
          {block.text.replace(/^[•·\-–]\s*/, "")}
        </p>
      );
    case "table":
      return (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <tbody>
              {(block.rows ?? []).map((row, r) => (
                <tr key={r} className={cn(r === 0 && "font-medium")}>
                  {row.map((cell, c) => (
                    <td key={c} dir="auto" className="border px-2.5 py-1.5 align-top">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "figure":
      return (
        <div className="flex items-center gap-2 rounded-lg border border-dashed px-3 py-2 text-sm text-muted-foreground">
          <ImageIcon className="size-4 shrink-0" aria-hidden="true" />
          <span dir="auto">{block.text || t.figure}</span>
        </div>
      );
    case "formula":
    case "code":
      return (
        <pre
          dir="ltr"
          className="overflow-x-auto rounded-lg bg-muted px-3 py-2 font-mono text-sm whitespace-pre-wrap"
        >
          {block.text}
        </pre>
      );
    case "caption":
    case "footnote":
      return (
        <p dir="auto" className="text-sm text-muted-foreground">
          {block.text}
        </p>
      );
    default:
      return (
        <p dir="auto" className="whitespace-pre-line">
          {block.text}
        </p>
      );
  }
}
