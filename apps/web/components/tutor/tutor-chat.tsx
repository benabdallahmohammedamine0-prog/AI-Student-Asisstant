"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  Baby,
  FileText,
  Lightbulb,
  LoaderCircle,
  RotateCcw,
  SendHorizontal,
  ShieldAlert,
  Trash2,
  TriangleAlert,
  X,
} from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import { directionOf } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiDelete, apiGet, apiPost } from "@/lib/api";
import { POLL_MS } from "@/lib/library";
import { type AIStatus, type CitedPage, citedPages } from "@/lib/summaries";
import {
  isAnswering,
  shortFileName,
  type TutorFile,
  type TutorMode,
  type TutorTurn,
} from "@/lib/tutor";
import { OriginBadge } from "@/components/learning/origin-badge";
import { CitationChip } from "@/components/learning/citation-chip";
import { summaryError } from "@/components/summary/summary-view";
import type { ViewerTarget } from "@/components/summary/pdf-viewer";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

// pdf.js needs browser APIs: the viewer is only loaded on the client.
const PdfViewer = dynamic(
  () => import("@/components/summary/pdf-viewer").then((m) => m.PdfViewer),
  { ssr: false },
);

/**
 * Questions on one PDF or a whole course (spec §4.7). Each answer is checked on the server: a
 * "from the course" block always carries a page; a click opens the PDF with the
 * passage highlighted. Follow-ups ("simpler", "an example") reuse the same passages.
 */
export function TutorChat({
  dict,
  locale,
  scope,
  title,
  files,
  initial,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  scope: { kind: "documents" | "courses"; id: string };
  /** The PDF's or the course's name, linked back to its page. */
  title: string;
  /** The PDFs that can be cited: one, or every ready PDF of the course. */
  files: TutorFile[];
  initial: TutorTurn[];
}) {
  const t = dict.tutor;
  const s = dict.summary;
  const [turns, setTurns] = useState<TutorTurn[]>(initial);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [consent, setConsent] = useState(false);
  const [target, setTarget] = useState<ViewerTarget>({ page: 1, boxes: [], nonce: 0 });
  const [shownFile, setShownFile] = useState(files[0]?.id ?? null);
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [mobileViewer, setMobileViewer] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const wholeCourse = scope.kind === "courses";
  const api = `/${scope.kind}/${scope.id}/tutor`;
  const pending = turns.find(isAnswering) ?? null;
  const needsConsent = !!status?.may_use_data;

  useEffect(() => {
    void apiGet<AIStatus>("/ai/status").then((r) => r.ok && setStatus(r.data));
  }, [turns.length]);

  // Poll the question being answered, then stop (spec §5: polling every 2–3 s).
  const pendingId = pending?.id;
  useEffect(() => {
    if (!pendingId) return;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      if (document.hidden) return;
      const r = await apiGet<TutorTurn>(`/tutor/${pendingId}`);
      if (!cancelled && r.ok) setTurns((all) => all.map((x) => (x.id === r.data.id ? r.data : x)));
    }, POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [pendingId]);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns]);

  async function send(mode: TutorMode, followUpOf: string | null = null) {
    if (mode === "ask" && !question.trim()) return;
    setBusy(true);
    setError(null);
    const r = await apiPost<TutorTurn>(api, {
      question: mode === "ask" ? question.trim() : "",
      mode,
      follow_up_of: followUpOf,
      language: locale,
      accept_data_use: consent,
    });
    setBusy(false);
    if (r.ok) {
      setTurns((all) => [...all, r.data]);
      if (mode === "ask") setQuestion("");
    } else {
      setError(summaryError(s, r.code));
    }
  }

  async function retry(turn: TutorTurn) {
    setError(null);
    const r = await apiPost<TutorTurn>(`/tutor/${turn.id}/retry`);
    if (r.ok) setTurns((all) => all.map((x) => (x.id === r.data.id ? r.data : x)));
    else setError(summaryError(s, r.code));
  }

  async function clear() {
    if (!window.confirm(t.clearConfirm)) return;
    const r = await apiDelete(api);
    if (r.ok) setTurns((all) => all.filter(isAnswering));
    else setError(summaryError(s, r.code));
  }

  function openCitation(key: string, citation: CitedPage) {
    setShownFile(citation.document_id ?? files[0]?.id ?? null);
    setActiveKey(key);
    setTarget((prev) => ({ page: citation.page, boxes: citation.boxes, nonce: prev.nonce + 1 }));
    setMobileViewer(true);
  }

  const canSend = !busy && !pending && !(needsConsent && !consent);

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <Link
          href={`/${locale}/${scope.kind}/${scope.id}`}
          dir="auto"
          className="w-fit text-sm text-muted-foreground hover:text-foreground"
        >
          {title}
        </Link>
        <h1 className="text-3xl font-semibold tracking-tight">{t.title}</h1>
        <p className="max-w-[70ch] text-sm text-muted-foreground">
          {wholeCourse ? t.introCourse : t.intro}
        </p>
        {wholeCourse && (
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {files.map((f) => (
              <li key={f.id} className="flex min-w-0 items-center gap-1.5">
                <FileText className="size-4 shrink-0 text-primary" aria-hidden="true" />
                <span dir="auto" className="truncate">
                  {f.filename}
                </span>
              </li>
            ))}
          </ul>
        )}
      </header>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(20rem,42%)]">
        <section aria-label={t.title} className="flex min-w-0 flex-col gap-6">
          {status?.is_mock && (
            <p className="max-w-[70ch] rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm">
              {t.mockNotice}
            </p>
          )}

          {turns.length === 0 && (
            <p className="max-w-[60ch] text-muted-foreground">{t.emptyChat}</p>
          )}

          <ol className="flex flex-col gap-8" aria-live="polite">
            {turns.map((turn, i) => (
              <li key={turn.id} className="flex flex-col gap-3">
                <Question turn={turn} labels={t} />
                <Answer
                  turn={turn}
                  dict={dict}
                  files={wholeCourse ? files : null}
                  activeKey={activeKey}
                  onCitation={openCitation}
                  onRetry={() => retry(turn)}
                  onFollowUp={
                    i === turns.length - 1 && turn.status === "done" && canSend
                      ? (mode) => send(mode, turn.id)
                      : null
                  }
                />
              </li>
            ))}
          </ol>
          <div ref={bottom} />

          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (canSend) void send("ask");
            }}
            className="sticky bottom-4 flex flex-col gap-3 rounded-xl border-2 border-foreground/85 bg-card p-3 shadow-[4px_4px_0_var(--grid)]"
          >
            {needsConsent && (
              <div className="flex flex-col gap-2 text-sm">
                <p className="flex items-center gap-2 font-semibold">
                  <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                  {s.consentTitle}
                </p>
                <p className="max-w-[70ch] text-muted-foreground">{t.consentBody}</p>
                <label className="flex items-start gap-2.5 font-medium">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-0.5 size-4 accent-primary"
                  />
                  {s.consentCheck}
                </label>
              </div>
            )}
            <label className="sr-only" htmlFor="tutor-question">
              {t.placeholder}
            </label>
            <textarea
              id="tutor-question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                // Enter sends, Shift+Enter starts a new line.
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (canSend) void send("ask");
                }
              }}
              placeholder={t.placeholder}
              maxLength={1000}
              rows={2}
              dir="auto"
              className="w-full resize-none bg-transparent text-base focus-visible:outline-none"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-muted-foreground">
                {status && format(t.quota, { used: status.used_today, limit: status.daily_limit })}
              </span>
              <div className="flex items-center gap-1">
                {turns.length > 0 && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={clear}
                    className="text-muted-foreground"
                  >
                    <Trash2 aria-hidden="true" />
                    {t.clear}
                  </Button>
                )}
                <Button type="submit" disabled={!canSend || !question.trim()}>
                  {busy ? (
                    <LoaderCircle className="animate-spin" aria-hidden="true" />
                  ) : (
                    <SendHorizontal className="rtl:rotate-180" aria-hidden="true" />
                  )}
                  {busy ? t.sending : t.send}
                </Button>
              </div>
            </div>
          </form>
        </section>

        <aside
          id="pdf-viewer"
          aria-label={s.viewer.title}
          className={cn(
            "fixed inset-0 z-50 flex-col bg-background lg:sticky lg:top-20 lg:z-auto lg:flex lg:h-[calc(100dvh-6rem)] lg:overflow-hidden lg:rounded-2xl lg:border",
            mobileViewer ? "flex" : "hidden",
          )}
        >
          <div className="flex items-center justify-between border-b px-4 py-2 lg:hidden">
            <span className="text-sm font-medium">{s.viewer.title}</span>
            <Button
              variant="ghost"
              size="icon"
              aria-label={s.viewer.close}
              onClick={() => setMobileViewer(false)}
            >
              <X aria-hidden="true" />
            </Button>
          </div>
          {activeKey === null && (
            <p className="hidden border-b px-4 py-2 text-xs text-muted-foreground lg:block">
              {s.viewer.hint}
            </p>
          )}
          <div className="min-h-0 flex-1">
            {shownFile && (
              // A new viewer per PDF: page count and page size start afresh.
              <PdfViewer
                key={shownFile}
                fileUrl={`/api/v1/documents/${shownFile}/file`}
                target={target}
                labels={s.viewer}
              />
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}

function Question({ turn, labels }: { turn: TutorTurn; labels: Dictionary["tutor"] }) {
  const text =
    turn.mode === "simpler"
      ? labels.askedSimpler
      : turn.mode === "example"
        ? labels.askedExample
        : turn.question;
  return (
    <div className="flex flex-col items-end gap-1">
      <span className="sr-only">{labels.you}</span>
      <p
        dir="auto"
        className="max-w-[85%] rounded-lg rounded-ee-sm bg-primary px-4 py-2.5 text-primary-foreground whitespace-pre-wrap"
      >
        {text}
      </p>
    </div>
  );
}

function Answer({
  turn,
  dict,
  files,
  activeKey,
  onCitation,
  onRetry,
  onFollowUp,
}: {
  turn: TutorTurn;
  dict: Dictionary;
  /** Set for a whole course: page chips then name their PDF. */
  files: TutorFile[] | null;
  activeKey: string | null;
  onCitation: (key: string, citation: CitedPage) => void;
  onRetry: () => void;
  onFollowUp: ((mode: TutorMode) => void) | null;
}) {
  const t = dict.tutor;
  const s = dict.summary;

  if (isAnswering(turn)) {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <LoaderCircle className="size-4 animate-spin text-primary" aria-hidden="true" />
        {t.thinking}
      </p>
    );
  }
  if (turn.status === "failed") {
    return (
      <div
        role="alert"
        className="flex flex-col items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-4 text-sm"
      >
        <p>{summaryError(s, turn.error_code)}</p>
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCcw aria-hidden="true" />
          {t.retry}
        </Button>
      </div>
    );
  }

  return (
    <div
      dir={directionOf(turn.language)}
      lang={turn.language}
      className="flex max-w-[70ch] flex-col gap-3"
    >
      <span className="sr-only">{t.tutor}</span>
      {turn.in_course === false && (
        <p className="flex items-start gap-2 rounded-lg border border-warning/40 bg-warning/10 p-3 text-sm">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
          {t.notInCourse}
        </p>
      )}
      {turn.blocks.map((block) => {
        const fromCourse = block.origin === "document";
        return (
          <div
            key={block.id}
            className={cn(
              "flex flex-col gap-2 border-s-[3px] py-1 ps-4",
              fromCourse ? "border-origin-course" : "border-dashed border-origin-ai/70",
            )}
          >
            <div className="flex flex-wrap items-center gap-1.5">
              <OriginBadge
                origin={block.origin}
                label={fromCourse ? s.fromCourse : s.aiSupplement}
              />
              {citedPages(block.citations).map((c) => {
                const key = `${turn.id}-${block.id}-${c.document_id}-${c.page}`;
                const file = files?.find((f) => f.id === c.document_id);
                return (
                  <CitationChip
                    key={key}
                    label={
                      file
                        ? format(t.citationIn, { file: shortFileName(file.filename), n: c.page })
                        : format(s.citation, { n: c.page })
                    }
                    description={
                      file
                        ? format(t.citationInLabel, { file: file.filename, n: c.page })
                        : format(s.citationLabel, { n: c.page })
                    }
                    active={activeKey === key}
                    title={c.quotes.join("\n")}
                    onClick={() => onCitation(key, c)}
                  />
                );
              })}
            </div>
            <p dir="auto" className="leading-relaxed whitespace-pre-wrap">
              {block.text}
            </p>
          </div>
        );
      })}
      {onFollowUp && (
        <div dir="auto" className="flex flex-wrap gap-2 pt-1">
          <Button variant="outline" size="sm" onClick={() => onFollowUp("simpler")}>
            <Baby aria-hidden="true" />
            {t.simpler}
          </Button>
          <Button variant="outline" size="sm" onClick={() => onFollowUp("example")}>
            <Lightbulb aria-hidden="true" />
            {t.example}
          </Button>
        </div>
      )}
    </div>
  );
}
