import { cn } from "@/lib/utils";

/**
 * Mark: a notebook page with its red margin, two lines of ink and one line
 * highlighted, the product's promise (every idea traced to its passage).
 * Colours come from the theme tokens, so the mark follows light and dark mode.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={cn("size-8", className)}>
      <rect
        x="4"
        y="3"
        width="24"
        height="26"
        rx="3"
        style={{ fill: "var(--card)", stroke: "var(--foreground)" }}
        strokeWidth="2"
      />
      <path d="M10 4v24" style={{ stroke: "var(--margin)" }} strokeWidth="1.6" />
      <rect x="12.5" y="9.5" width="12" height="5" rx="1" style={{ fill: "var(--highlight)" }} />
      <path
        d="M13.5 12h10M13.5 18h10M13.5 23h6.5"
        style={{ stroke: "var(--primary)" }}
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Wordmark beside the mark. `tone` is kept for call sites; both tones read on paper. */
export function Logo({ className }: { className?: string; tone?: "dark" | "light" }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <LogoMark />
      <span className="font-heading text-[1rem] leading-tight font-bold tracking-tight text-foreground">
        AI Study
        <span className="block font-medium text-muted-foreground">Assistant</span>
      </span>
    </span>
  );
}
