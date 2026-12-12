"use client";

import { useState } from "react";
import type { BoundingBox } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { OriginBadge } from "@/components/learning/origin-badge";
import { CitationChip } from "@/components/learning/citation-chip";
import { Button } from "@/components/ui/button";
import type { previewTrace } from "@/lib/preview/sample-data";

// A4 page in PDF points: bbox coordinates are expressed in this space (spec §6.4).
const PAGE_W = 595;
const PAGE_H = 842;

/** Decorative text lines of the page thumbnail: [top, width%] in points. */
const LINES: [number, number][] = [
  [70, 46],
  [124, 92],
  [140, 88],
  [156, 94],
  [172, 90],
  [188, 52],
  [230, 38],
  [262, 93],
  [278, 86],
  [306, 92],
  [322, 95],
  [338, 89],
  [354, 70],
  [396, 90],
  [412, 94],
  [428, 61],
  [470, 88],
  [486, 92],
  [502, 80],
  [518, 47],
  [560, 91],
  [576, 85],
  [592, 93],
  [608, 66],
  [650, 90],
  [666, 72],
];

/**
 * The dashboard's signature element: a summary excerpt where each "from the course"
 * block points at its source passage. Hovering or focusing a page chip highlights the
 * cited region on the page thumbnail — the interaction the Phase 4 PDF viewer will have.
 */
export function TracePanel({ dict, trace }: { dict: Dictionary; trace: typeof previewTrace }) {
  const [active, setActive] = useState<string>(trace.blocks[0].id);
  const activeBox = trace.blocks.find((b) => b.id === active)?.citations[0]?.bbox as
    BoundingBox | undefined;

  return (
    <section
      aria-labelledby="trace-title"
      className="grid overflow-hidden rounded-2xl border bg-card lg:grid-cols-[minmax(0,1fr)_17rem]"
    >
      <div className="p-6 sm:p-8">
        <h2 id="trace-title" className="text-sm font-medium text-muted-foreground">
          {dict.trace.title}
        </h2>
        {/* Course content keeps its own direction (dir="auto"): a French course stays LTR in the Arabic UI. */}
        <p dir="auto" className="mt-2 text-xl font-semibold tracking-tight">
          {trace.courseTitle}
        </p>
        <p dir="auto" className="mt-0.5 text-sm text-muted-foreground">
          {trace.chapter}
        </p>

        <ol className="mt-6 flex flex-col gap-5">
          {trace.blocks.map((block) => {
            const fromCourse = block.origin === "document";
            return (
              <li
                key={block.id}
                className="border-s-2 ps-4 transition-colors data-[active=true]:border-origin-course"
                data-active={fromCourse && block.id === active}
              >
                <div className="flex flex-wrap items-center gap-2">
                  <OriginBadge
                    origin={block.origin}
                    label={fromCourse ? dict.trace.fromCourse : dict.trace.aiSupplement}
                  />
                  {block.citations.map((c) => (
                    <CitationChip
                      key={`${block.id}-${c.page}`}
                      label={format(dict.trace.page, { n: c.page })}
                      description={format(dict.trace.pageOf, { n: c.page })}
                      active={block.id === active}
                      onMouseEnter={() => setActive(block.id)}
                      onFocus={() => setActive(block.id)}
                      onClick={() => setActive(block.id)}
                    />
                  ))}
                </div>
                <p dir="auto" className="mt-2 max-w-[68ch] text-[0.95rem] leading-relaxed">
                  {block.text}
                </p>
              </li>
            );
          })}
        </ol>

        <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-3">
          <Button size="lg" variant="outline" disabled>
            {dict.trace.open}
          </Button>
          <p className="text-xs text-muted-foreground">{dict.trace.hint}</p>
        </div>
      </div>

      {/* Page thumbnail — the PDF stays left-to-right whatever the interface direction. */}
      <div className="flex items-center justify-center border-t bg-muted/60 p-6 lg:border-t-0 lg:border-s">
        <figure dir="ltr" className="w-full max-w-56">
          <svg
            viewBox={`0 0 ${PAGE_W} ${PAGE_H}`}
            role="img"
            aria-label={format(dict.trace.pageOf, { n: trace.page })}
            className="w-full rounded-md bg-white shadow-[0_1px_2px_rgba(23,21,43,0.08),0_8px_24px_-12px_rgba(23,21,43,0.25)]"
          >
            {LINES.map(([top, width]) => (
              <rect
                key={top}
                x={56}
                y={top}
                width={((PAGE_W - 112) * width) / 100}
                height={top === 70 || top === 230 ? 14 : 7}
                rx={3}
                fill="#17152B"
                opacity={top === 70 || top === 230 ? 0.55 : 0.14}
              />
            ))}
            {activeBox && (
              <rect
                x={activeBox[0] - 8}
                y={activeBox[1] - 8}
                width={activeBox[2] - activeBox[0] + 16}
                height={activeBox[3] - activeBox[1] + 16}
                rx={8}
                fill="#3478F6"
                fillOpacity={0.14}
                stroke="#3478F6"
                strokeWidth={3}
                className="transition-[y,height] duration-300 ease-out"
              />
            )}
          </svg>
          <figcaption className="mt-3 text-center text-xs text-muted-foreground tabular-nums">
            {format(dict.trace.pageOf, { n: trace.page })}
          </figcaption>
        </figure>
      </div>
    </section>
  );
}
