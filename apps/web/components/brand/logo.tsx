import { cn } from "@/lib/utils";

/**
 * Mark: a course page whose folded corner is the brand violet, with a blue
 * citation dot — the product's promise (every idea linked to its page).
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={cn("size-8", className)}>
      <path d="M7 3h13l7 7v17a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" fill="#FFFFFF" />
      <path d="M20 3l7 7h-5a2 2 0 0 1-2-2V3Z" fill="#6654D9" />
      <rect x="9" y="14" width="12" height="2" rx="1" fill="#17152B" opacity=".35" />
      <rect x="9" y="19" width="9" height="2" rx="1" fill="#17152B" opacity=".35" />
      <circle cx="22.5" cy="20" r="2.5" fill="#3478F6" />
    </svg>
  );
}

/** `tone="dark"` on the ink rail (default), `tone="light"` on the paper background. */
export function Logo({ className, tone = "dark" }: { className?: string; tone?: "dark" | "light" }) {
  return (
    <span className={cn("flex items-center gap-2.5", className)}>
      <LogoMark className={tone === "light" ? "drop-shadow-[0_0_0.5px_#17152B]" : undefined} />
      <span
        className={cn(
          "text-[0.95rem] leading-tight font-semibold tracking-tight",
          tone === "dark" ? "text-white" : "text-foreground",
        )}
      >
        AI Study
        <span
          className={cn(
            "block font-normal",
            tone === "dark" ? "text-sidebar-foreground" : "text-muted-foreground",
          )}
        >
          Assistant
        </span>
      </span>
    </span>
  );
}
