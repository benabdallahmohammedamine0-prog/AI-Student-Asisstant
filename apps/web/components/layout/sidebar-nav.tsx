import Link from "next/link";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { navItems } from "@/lib/navigation";
import { cn } from "@/lib/utils";
import { Logo } from "@/components/brand/logo";

interface SidebarNavProps {
  dict: Dictionary;
  locale: LanguageCode;
  /** Omitted until real quotas exist (computed from ai_usage_logs, phase 4). */
  quota?: { used: number; limit: number };
  activeKey?: string;
}

/** Paper navigation rail. Used as the desktop sidebar and inside the mobile drawer. */
export function SidebarNav({ dict, locale, quota, activeKey = "dashboard" }: SidebarNavProps) {
  return (
    <div className="flex h-full flex-col gap-8 border-e border-sidebar-border bg-sidebar px-4 py-6 text-sidebar-foreground">
      <Link
        href={`/${locale}`}
        className="rounded-lg px-2 focus-visible:ring-3 focus-visible:ring-sidebar-ring focus-visible:outline-none"
      >
        <Logo />
      </Link>

      <nav aria-label={dict.nav.label} className="flex-1">
        <ul className="flex flex-col gap-0.5">
          {navItems.map(({ key, href, icon: Icon, available }) => {
            const active = key === activeKey;
            const content = (
              <>
                <Icon className="size-4 shrink-0" aria-hidden="true" />
                <span className="flex-1 truncate">{dict.nav[key]}</span>
                {!available && (
                  <span className="text-[0.7rem] text-sidebar-foreground/60">{dict.nav.soon}</span>
                )}
              </>
            );
            const base =
              "flex h-9 items-center gap-3 rounded-md border border-transparent px-2.5 text-sm";
            return (
              <li key={key}>
                {available ? (
                  <Link
                    href={`/${locale}${href}`}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      base,
                      "transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
                      "focus-visible:ring-3 focus-visible:ring-sidebar-ring focus-visible:outline-none",
                      active &&
                        "border-sidebar-border bg-sidebar-accent font-semibold text-sidebar-accent-foreground shadow-[inset_3px_0_0_var(--sidebar-primary)] rtl:shadow-[inset_-3px_0_0_var(--sidebar-primary)]",
                    )}
                  >
                    {content}
                  </Link>
                ) : (
                  <span
                    aria-disabled="true"
                    className={cn(base, "cursor-default text-sidebar-foreground/55")}
                  >
                    {content}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      </nav>

      {quota && (
        <section
          aria-labelledby="quota-title"
          className="rounded-md border border-sidebar-border bg-sidebar-accent p-3.5"
        >
          <h2 id="quota-title" className="text-xs font-medium text-sidebar-accent-foreground">
            {dict.quota.title}
          </h2>
          <p className="mt-1 text-sm tabular-nums">
            {format(dict.quota.value, { used: quota.used, limit: quota.limit })}
          </p>
          <div
            role="progressbar"
            aria-labelledby="quota-title"
            aria-valuemin={0}
            aria-valuemax={quota.limit}
            aria-valuenow={quota.used}
            className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-sidebar-border"
          >
            <div
              className="h-full rounded-full bg-sidebar-primary"
              style={{ width: `${Math.round((quota.used / quota.limit) * 100)}%` }}
            />
          </div>
          <p className="mt-2.5 text-xs leading-relaxed text-sidebar-foreground/70">
            {dict.quota.hint}
          </p>
        </section>
      )}
    </div>
  );
}
