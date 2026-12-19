"use client";

import { useEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import { ChevronLeft, ChevronRight, LoaderCircle } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import type { Box } from "@/lib/summaries";
import { Button } from "@/components/ui/button";

// The pdf.js worker is bundled with the app (no CDN, nothing sent to a third party).
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

export interface ViewerTarget {
  page: number;
  /** Every cited passage of that page, from top to bottom. */
  boxes: Box[];
  /** Changes on every click, so clicking the same citation again re-scrolls to it. */
  nonce: number;
}

const NO_BOXES: Box[] = [];

/**
 * The course PDF, one page at a time, with the cited passages highlighted (spec §4.11).
 * Boxes come from the extraction in PDF points (top-left origin): on screen they are
 * only scaled by displayed width / page width.
 */
export function PdfViewer({
  fileUrl,
  target,
  labels,
}: {
  fileUrl: string;
  target: ViewerTarget;
  labels: Dictionary["summary"]["viewer"];
}) {
  const frame = useRef<HTMLDivElement>(null);
  const mark = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [pages, setPages] = useState(0);
  const [page, setPage] = useState(target.page);
  const [pointWidth, setPointWidth] = useState<number | null>(null);
  const [shown, setShown] = useState<ViewerTarget>(target);

  // A new citation click moves to its page (React's "adjust state on prop change").
  if (target.nonce !== shown.nonce) {
    setShown(target);
    setPage(target.page);
  }

  useEffect(() => {
    const node = frame.current;
    if (!node) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  const boxes = shown.page === page ? shown.boxes : NO_BOXES;
  const scale = pointWidth && width ? width / pointWidth : 0;

  useEffect(() => {
    if (boxes.length && scale)
      mark.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [boxes, scale, shown.nonce]);

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between gap-2 border-b px-3 py-2">
        <Button
          variant="ghost"
          size="icon"
          aria-label={labels.prev}
          disabled={page <= 1}
          onClick={() => setPage((p) => p - 1)}
        >
          <ChevronLeft className="rtl:rotate-180" aria-hidden="true" />
        </Button>
        <span className="text-sm tabular-nums text-muted-foreground" aria-live="polite">
          {pages ? format(labels.page, { n: page, total: pages }) : labels.loading}
        </span>
        <Button
          variant="ghost"
          size="icon"
          aria-label={labels.next}
          disabled={!pages || page >= pages}
          onClick={() => setPage((p) => p + 1)}
        >
          <ChevronRight className="rtl:rotate-180" aria-hidden="true" />
        </Button>
      </div>
      <div className="min-h-0 flex-1 overflow-auto bg-muted/40 p-3">
        <div ref={frame} dir="ltr" className="relative mx-auto w-full max-w-[52rem]">
          <Document
            file={fileUrl}
            options={{ withCredentials: true }}
            onLoadSuccess={({ numPages }) => setPages(numPages)}
            loading={<Status label={labels.loading} busy />}
            error={<Status label={labels.error} />}
          >
            {width > 0 && (
              <div className="relative shadow-sm">
                <Page
                  pageNumber={page}
                  width={width}
                  renderTextLayer={false}
                  renderAnnotationLayer={false}
                  loading={<div style={{ height: width * 1.3 }} />}
                  onLoadSuccess={(p) => setPointWidth(p.view[2] - p.view[0])}
                />
                {scale > 0 &&
                  boxes.map((box, i) => (
                    <div
                      key={box.join()}
                      ref={i === 0 ? mark : undefined}
                      aria-hidden="true"
                      data-testid="pdf-highlight"
                      className="pointer-events-none absolute rounded-[2px] bg-highlight/55 mix-blend-multiply ring-1 ring-highlight motion-safe:animate-in motion-safe:fade-in"
                      style={{
                        left: box[0] * scale - 3,
                        top: box[1] * scale - 3,
                        width: (box[2] - box[0]) * scale + 6,
                        height: (box[3] - box[1]) * scale + 6,
                      }}
                    />
                  ))}
              </div>
            )}
          </Document>
        </div>
      </div>
    </div>
  );
}

function Status({ label, busy }: { label: string; busy?: boolean }) {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-sm text-muted-foreground">
      {busy && <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />}
      {label}
    </div>
  );
}
