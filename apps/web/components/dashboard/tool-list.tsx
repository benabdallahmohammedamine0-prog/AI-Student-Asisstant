import type { Dictionary } from "@/i18n/dictionaries";
import { cn } from "@/lib/utils";
import { navItems } from "@/lib/navigation";

const TOOL_KEYS = ["studio", "visual", "mindmaps", "tutor", "practice", "export"] as const;

/** Quick access to the learning tools. None is built yet, and the list says so. */
export function ToolList({ dict, className }: { dict: Dictionary; className?: string }) {
  return (
    <section aria-labelledby="tools-title">
      <h2 id="tools-title" className="text-lg font-semibold tracking-tight">
        {dict.tools.title}
      </h2>
      <ul className={cn("mt-4 grid gap-2 sm:grid-cols-2", className ?? "xl:grid-cols-1")}>
        {TOOL_KEYS.map((key) => {
          const Icon = navItems.find((n) => n.key === key)!.icon;
          return (
            <li key={key} className="flex items-start gap-3 rounded-lg border bg-card px-3.5 py-3">
              <Icon className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="flex items-center justify-between gap-2 text-sm font-medium">
                  {dict.nav[key]}
                  <span className="text-xs font-normal text-muted-foreground">{dict.nav.soon}</span>
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">{dict.tools[key]}</p>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
