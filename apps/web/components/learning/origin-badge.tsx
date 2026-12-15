import { FileText, Sparkles } from "lucide-react";
import type { ContentOrigin } from "@ai-study/shared";
import { cn } from "@/lib/utils";

/**
 * Provenance badge (spec §4.5, §7). Colour AND icon AND text label:
 * the information never relies on colour alone.
 */
export function OriginBadge({
  origin,
  label,
  className,
}: {
  origin: ContentOrigin;
  label: string;
  className?: string;
}) {
  const fromCourse = origin === "document";
  const Icon = fromCourse ? FileText : Sparkles;
  return (
    <span
      data-origin={origin}
      className={cn(
        "inline-flex items-center gap-1 rounded-[4px] border px-1.5 py-0.5 text-xs font-medium",
        // Course = ink (solid), AI supplement = pencil (dashed): shape, colour and label.
        fromCourse
          ? "border-origin-course/25 bg-origin-course-soft text-origin-course"
          : "border-dashed border-origin-ai/50 bg-origin-ai-soft text-origin-ai",
        className,
      )}
    >
      <Icon className="size-3" aria-hidden="true" />
      {label}
    </span>
  );
}
