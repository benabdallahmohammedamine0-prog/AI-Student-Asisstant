"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Flag, LoaderCircle, Pencil, RotateCcw, Trash2, TriangleAlert, X } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import { directionOf } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiDelete, apiPatch, apiPost } from "@/lib/api";
import {
  isGenerating,
  type CitedPage,
  citedPages,
  type SummaryBlock,
  type SummaryDetail,
  type SummarySection,
} from "@/lib/summaries";
import { OriginBadge } from "@/components/learning/origin-badge";
import { CitationChip } from "@/components/learning/citation-chip";
import { VisualsPanel } from "@/components/visuals/visuals-panel";
import { RevisionPanel } from "@/components/revision/revision-panel";
import { ExportButton } from "@/components/exports/export-button";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/components/library/use-poll";
import { MetaLine } from "@/components/library/meta-line";
import { cn } from "@/lib/utils";
import type { ViewerTarget } from "./pdf-viewer";

// pdf.js needs browser APIs: the viewer is only loaded on the client.
const PdfViewer = dynamic(() => import("./pdf-viewer").then((m) => m.PdfViewer), { ssr: false });

type Labels = Dictionary["summary"];

export function summaryError(labels: Labels, code: string | null | undefined): string {
  const errors = labels.errors as Record<string, string>;
  return (code && errors[code]) || errors.unknown;
}

/**
 * A generated summary next to its PDF. Every "from the course" block carries page
 * chips; a click opens the viewer at that page with the passage highlighted.
 */
export function SummaryView({
  dict,
  locale,
  initial,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  initial: SummaryDetail;
}) {
  const t = dict.summary;
  const router = useRouter();
  const [summary, setSummary] = usePoll<SummaryDetail>(
    `/summaries/${initial.id}`,
    initial,
    isGenerating,
  );
  const [target, setTarget] = useState<ViewerTarget>({ page: 1, boxes: [], nonce: 0 });
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [mobileViewer, setMobileViewer] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const content = summary.content;
  const dir = directionOf(summary.language);
  const languageName = new Intl.DisplayNames([locale], { type: "language" }).of(summary.language);

  function openCitation(key: string, citation: Pick<CitedPage, "page" | "boxes">) {
    setActiveKey(key);
    setTarget((prev) => ({ page: citation.page, boxes: citation.boxes, nonce: prev.nonce + 1 }));
    setMobileViewer(true);
  }

  /** A page chip below the viewer: show the page, then scroll back up to the viewer. */
  function openPage(key: string, page: number) {
    openCitation(key, { page, boxes: [] });
    document.getElementById("pdf-viewer")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function replaceBlock(updated: SummaryBlock) {
    setSummary((s) => ({
      ...s,
      is_edited: true,
      content: {
        ...s.content,
        sections: s.content.sections?.map((section) => ({
          ...section,
          blocks: section.blocks.map((b) => (b.id === updated.id ? updated : b)),
        })),
      },
    }));
  }

  async function retry() {
    setError(null);
    const r = await apiPost<SummaryDetail>(`/summaries/${summary.id}/retry`);
    if (r.ok) setSummary(r.data);
    else setError(summaryError(t, r.code));
  }

  async function remove() {
    if (!window.confirm(t.deleteConfirm)) return;
    const r = await apiDelete(`/summaries/${summary.id}`);
    if (r.ok) router.push(`/${locale}/documents/${summary.document_id}`);
    else setError(summaryError(t, r.code));
  }

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <Link
          href={`/${locale}/documents/${summary.document_id}`}
          dir="auto"
          className="w-fit text-sm text-muted-foreground hover:text-foreground"
        >
          {summary.document_filename}
        </Link>
        <h1 dir="auto" className="text-3xl font-semibold tracking-tight text-balance">
          {content.title || summary.course_title}
        </h1>
        <p className="text-sm text-muted-foreground">
          <MetaLine
            locale={locale}
            parts={[languageName, t.levels[summary.level], t.lengths[summary.length]]}
          />
        </p>
        {summary.status === "done" && <ExportButton dict={dict} summaryId={summary.id} />}
      </header>

      {summary.is_mock && (
        <p className="max-w-[70ch] rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm">
          {t.mockNotice}
        </p>
      )}

      {isGenerating(summary) && (
        <section
          aria-live="polite"
          className="flex max-w-2xl flex-col gap-3 rounded-2xl border bg-card p-6 sm:p-8"
        >
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <LoaderCircle className="size-5 animate-spin text-primary" aria-hidden="true" />
            {t.pendingTitle}
          </h2>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            <div className="h-full w-1/3 animate-pulse rounded-full bg-primary" />
          </div>
          <p className="text-sm text-muted-foreground">{t.pendingBody}</p>
        </section>
      )}

      {summary.status === "failed" && (
        <section
          role="alert"
          className="flex max-w-2xl flex-col items-start gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 p-6"
        >
          <h2 className="font-semibold text-destructive">{t.failedTitle}</h2>
          <p className="text-sm">{summaryError(t, summary.error_code)}</p>
          <Button variant="outline" onClick={retry}>
            <RotateCcw aria-hidden="true" />
            {t.retry}
          </Button>
        </section>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      {summary.status === "done" && (
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(20rem,42%)]">
          <article dir={dir} lang={summary.language} className="flex min-w-0 flex-col gap-10">
            <p dir={directionOf(locale)} className="max-w-[70ch] text-sm text-muted-foreground">
              {t.legend}
            </p>
            {content.sections?.map((section, i) => (
              <SectionView
                key={`${section.key}-${i}`}
                section={section}
                labels={t}
                summaryId={summary.id}
                activeKey={activeKey}
                onCitation={openCitation}
                onEdited={replaceBlock}
              />
            ))}
            {!!content.gaps?.length && (
              <section className="flex flex-col gap-3 rounded-xl border border-warning/40 bg-warning/5 p-5">
                <h2 className="flex items-center gap-2 font-semibold">
                  <TriangleAlert className="size-4 text-warning" aria-hidden="true" />
                  {t.gapsTitle}
                </h2>
                <ul className="flex flex-col gap-2 text-sm">
                  {content.gaps.map((gap, i) => (
                    <li key={i} className="flex flex-wrap items-center gap-2">
                      {gap.page !== null && (
                        <CitationChip
                          label={format(t.citation, { n: gap.page })}
                          description={format(t.citationLabel, { n: gap.page })}
                          onClick={() => openCitation(`gap-${i}`, { page: gap.page!, boxes: [] })}
                        />
                      )}
                      <span dir="auto">{gap.note}</span>
                    </li>
                  ))}
                </ul>
              </section>
            )}
            <footer className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-xs text-muted-foreground">
              <span>
                {summary.is_mock
                  ? t.generatedByMock
                  : format(t.generatedBy, { model: summary.model })}
              </span>
              <Button variant="ghost" size="sm" onClick={remove} className="text-destructive">
                <Trash2 aria-hidden="true" />
                {t.delete}
              </Button>
            </footer>
          </article>

          <aside
            id="pdf-viewer"
            aria-label={t.viewer.title}
            className={cn(
              "fixed inset-0 z-50 flex-col bg-background lg:sticky lg:top-20 lg:z-auto lg:flex lg:h-[calc(100dvh-6rem)] lg:overflow-hidden lg:rounded-2xl lg:border",
              mobileViewer ? "flex" : "hidden",
            )}
          >
            <div className="flex items-center justify-between border-b px-4 py-2 lg:hidden">
              <span className="text-sm font-medium">{t.viewer.title}</span>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t.viewer.close}
                onClick={() => setMobileViewer(false)}
              >
                <X aria-hidden="true" />
              </Button>
            </div>
            {activeKey === null && (
              <p className="hidden border-b px-4 py-2 text-xs text-muted-foreground lg:block">
                {t.viewer.hint}
              </p>
            )}
            <div className="min-h-0 flex-1">
              <PdfViewer
                fileUrl={`/api/v1/documents/${summary.document_id}/file`}
                target={target}
                labels={t.viewer}
              />
            </div>
          </aside>
        </div>
      )}
      {/* Full width, below the sticky viewer: diagrams and mind maps need room.
          A page chip scrolls back up to the viewer, which shows the cited page. */}
      {summary.status === "done" && (
        <div dir={directionOf(locale)} className="flex flex-col gap-8">
          <VisualsPanel
            dict={dict}
            summaryId={summary.id}
            language={summary.language}
            onPage={openPage}
            describeError={(code) => summaryError(t, code)}
          />
          <RevisionPanel
            dict={dict}
            locale={locale}
            summaryId={summary.id}
            language={summary.language}
            onPage={openPage}
            describeError={(code) => summaryError(t, code)}
          />
        </div>
      )}
    </div>
  );
}

function SectionView({
  section,
  labels,
  summaryId,
  activeKey,
  onCitation,
  onEdited,
}: {
  section: SummarySection;
  labels: Labels;
  summaryId: string;
  activeKey: string | null;
  onCitation: (key: string, citation: CitedPage) => void;
  onEdited: (block: SummaryBlock) => void;
}) {
  return (
    <section className="flex flex-col gap-4">
      <h2 dir="auto" className="text-xl font-semibold tracking-tight">
        {section.title || labels.sections[section.key]}
      </h2>
      <div className="flex flex-col gap-3">
        {section.blocks.map((block) => (
          <BlockCard
            key={block.id}
            block={block}
            labels={labels}
            summaryId={summaryId}
            activeKey={activeKey}
            onCitation={onCitation}
            onEdited={onEdited}
          />
        ))}
      </div>
    </section>
  );
}

function BlockCard({
  block,
  labels,
  summaryId,
  activeKey,
  onCitation,
  onEdited,
}: {
  block: SummaryBlock;
  labels: Labels;
  summaryId: string;
  activeKey: string | null;
  onCitation: (key: string, citation: CitedPage) => void;
  onEdited: (block: SummaryBlock) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(block.text);
  const [reporting, setReporting] = useState(false);
  const [report, setReport] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fromCourse = block.origin === "document";

  async function save() {
    setBusy(true);
    const r = await apiPatch<SummaryBlock>(`/summaries/${summaryId}/blocks/${block.id}`, {
      text: draft,
    });
    setBusy(false);
    if (r.ok) {
      onEdited(r.data);
      setEditing(false);
    } else setNote(summaryError(labels, r.code));
  }

  async function sendReport() {
    setBusy(true);
    const r = await apiPost(`/summaries/${summaryId}/reports`, {
      block_id: block.id,
      message: report,
    });
    setBusy(false);
    if (r.ok) {
      setReporting(false);
      setReport("");
      setNote(labels.reportThanks);
    } else setNote(summaryError(labels, r.code));
  }

  return (
    <div
      data-origin={block.origin}
      className={cn(
        "group flex flex-col gap-2.5 border-s-[3px] py-1 ps-4",
        fromCourse ? "border-origin-course" : "border-dashed border-origin-ai/70",
        block.type === "key_point" && "rounded-e-md bg-highlight/20 py-3 pe-3",
      )}
    >
      <div className="flex flex-wrap items-center gap-1.5">
        <OriginBadge
          origin={block.origin}
          label={fromCourse ? labels.fromCourse : labels.aiSupplement}
        />
        {citedPages(block.citations).map((c) => {
          const key = `${block.id}-${c.page}`;
          return (
            <CitationChip
              key={key}
              label={format(labels.citation, { n: c.page })}
              description={format(labels.citationLabel, { n: c.page })}
              active={activeKey === key}
              title={c.quotes.join("\n")}
              onClick={() => onCitation(key, c)}
            />
          );
        })}
        {block.reclassified && (
          <span className="text-xs text-muted-foreground">{labels.unverified}</span>
        )}
        {block.edited && <span className="text-xs text-muted-foreground">{labels.edited}</span>}
        <span className="ms-auto flex gap-0.5 opacity-70 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
          {!block.rows && (
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={labels.edit}
              title={labels.edit}
              onClick={() => {
                setDraft(block.text);
                setEditing((v) => !v);
              }}
            >
              <Pencil aria-hidden="true" />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={labels.report}
            title={labels.report}
            onClick={() => setReporting((v) => !v)}
          >
            <Flag aria-hidden="true" />
          </Button>
        </span>
      </div>

      {editing ? (
        <div className="flex flex-col gap-2">
          <textarea
            dir="auto"
            value={draft}
            maxLength={4000}
            rows={Math.min(10, Math.max(3, Math.ceil(draft.length / 80)))}
            onChange={(e) => setDraft(e.target.value)}
            className="w-full rounded-lg border bg-background p-3 leading-relaxed focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          />
          <div className="flex gap-2">
            <Button size="sm" onClick={save} disabled={busy || !draft.trim()}>
              {labels.save}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
              {labels.cancel}
            </Button>
          </div>
        </div>
      ) : (
        <BlockBody block={block} />
      )}

      {reporting && (
        <div className="flex flex-col gap-2">
          <textarea
            dir="auto"
            value={report}
            maxLength={1000}
            rows={2}
            placeholder={labels.reportPlaceholder}
            onChange={(e) => setReport(e.target.value)}
            className="w-full rounded-lg border bg-background p-3 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          />
          <div className="flex gap-2">
            <Button size="sm" onClick={sendReport} disabled={busy || report.trim().length < 3}>
              {labels.reportSend}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setReporting(false)}>
              {labels.cancel}
            </Button>
          </div>
        </div>
      )}
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
    </div>
  );
}

function BlockBody({ block }: { block: SummaryBlock }) {
  return (
    <div className="flex max-w-[70ch] flex-col gap-2 leading-relaxed">
      {block.type === "formula" ? (
        <pre
          dir="ltr"
          className="overflow-x-auto rounded-lg bg-muted px-3 py-2 font-mono text-sm whitespace-pre-wrap"
        >
          {block.text}
        </pre>
      ) : (
        block.text && (
          <p dir="auto" className="whitespace-pre-line">
            {block.term && <strong className="font-semibold">{block.term} — </strong>}
            {block.term && block.text.startsWith(block.term)
              ? block.text.slice(block.term.length).replace(/^\s*[:—-]\s*/, "")
              : block.text}
          </p>
        )
      )}
      {block.items && (
        <ul className="flex flex-col gap-1">
          {block.items.map((item, i) => (
            <li
              key={i}
              dir="auto"
              className="relative ps-5 before:absolute before:start-1 before:text-muted-foreground before:content-['•']"
            >
              {item}
            </li>
          ))}
        </ul>
      )}
      {block.rows && block.rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr>
                {block.rows[0].map((cell, c) => (
                  <th
                    key={c}
                    dir="auto"
                    className="border bg-muted/60 px-2.5 py-1.5 text-start font-medium"
                  >
                    {cell}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.slice(1).map((row, r) => (
                <tr key={r}>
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
      )}
    </div>
  );
}
