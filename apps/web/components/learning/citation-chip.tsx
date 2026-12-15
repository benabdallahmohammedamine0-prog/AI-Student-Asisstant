"use client";

import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/**
 * Clickable page reference (spec §4.11). In Phase 4 a click opens the PDF viewer
 * at this page with the passage highlighted; for now it reports hover/focus so the
 * preview can highlight the passage on the page thumbnail.
 */
export function CitationChip({
  label,
  description,
  active,
  className,
  ...props
}: ComponentProps<"button"> & { label: string; description: string; active?: boolean }) {
  return (
    <button
      type="button"
      aria-label={description}
      aria-pressed={active}
      className={cn(
        "inline-flex h-6 items-center rounded-[4px] border-[1.5px] px-2 text-xs font-semibold tabular-nums transition-colors",
        "border-origin-course/60 text-origin-course hover:border-origin-course hover:bg-highlight hover:text-on-highlight",
        "focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
        active && "border-origin-course bg-highlight text-on-highlight",
        className,
      )}
      {...props}
    >
      {label}
    </button>
  );
}
