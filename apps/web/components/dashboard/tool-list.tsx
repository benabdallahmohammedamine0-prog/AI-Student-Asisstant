import Link from "next/link";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { cn } from "@/lib/utils";
import { navItems } from "@/lib/navigation";

const TOOL_KEYS = ["studio", "visual", "mindmaps", "tutor", "practice", "export"] as const;

/**
 * Quick access to the learning tools. Availability comes from the navigation
 * (lib/navigation.ts), so only a module that is not built says "Soon". With a
 * `locale`, built tools are links; the public preview passes none.
 */
export function ToolList({
  dict,
  locale,
  className,
}: {
  dict: Dictionary;
  locale?: LanguageCode;
  className?: string;
}) {
  return (
    <section aria-labelledby="tools-title">
      <h2 id="tools-title" className="text-lg font-semibold tracking-tight">
        {dict.tools.title}
      </h2>
      <ul className={cn("mt-4 grid gap-2 sm:grid-cols-2", className ?? "xl:grid-cols-1")}>
        {TOOL_KEYS.map((key) => {
          const item = navItems.find((n) => n.key === key)!;
          const Icon = item.icon;
          const body = (
            <>
              <Icon
                className={cn(
                  "mt-0.5 size-4 shrink-0",
                  item.available ? "text-primary" : "text-muted-foreground",
                )}
                aria-hidden="true"
              />
              <div className="min-w-0 flex-1">
                <p className="flex items-center justify-between gap-2 text-sm font-semibold">
                  {dict.nav[key]}
                  {!item.available && (
                    <span className="rounded-[4px] border border-dashed px-1.5 text-xs font-normal text-muted-foreground">
                      {dict.nav.soon}
                    </span>
                  )}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">{dict.tools[key]}</p>
              </div>
            </>
          );
          const box = "flex h-full items-start gap-3 rounded-md border bg-card px-3.5 py-3";
          return (
            <li key={key}>
              {item.available && locale ? (
                <Link
                  href={`/${locale}${item.href}`}
                  className={cn(
                    box,
                    "transition-colors hover:border-primary/50 hover:bg-accent",
                    "focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                  )}
                >
                  {body}
                </Link>
              ) : (
                <div className={cn(box, !item.available && "border-dashed bg-card/60")}>{body}</div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
