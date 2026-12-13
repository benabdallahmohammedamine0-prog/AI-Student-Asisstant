import Link from "next/link";
import type { ReactNode } from "react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { Logo } from "@/components/brand/logo";
import { OriginBadge } from "@/components/learning/origin-badge";
import { LanguageSelector } from "@/components/layout/language-selector";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { LegalLinks } from "@/components/legal/legal-page";

/**
 * Two-panel frame for sign-in pages. The ink panel repeats the product promise
 * with a real-looking summary block: course text, its origin, its page.
 */
export function AuthShell({
  dict,
  locale,
  children,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  children: ReactNode;
}) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-sidebar p-10 text-sidebar-foreground lg:flex">
        <Link
          href={`/${locale}/login`}
          className="w-fit rounded-lg focus-visible:ring-3 focus-visible:ring-sidebar-ring focus-visible:outline-none"
        >
          <Logo />
        </Link>

        <div className="max-w-md">
          <p className="text-[1.75rem] leading-snug font-semibold tracking-tight text-balance text-white">
            {dict.auth.brandLine}
          </p>
          <figure
            className="mt-10 rounded-2xl border border-sidebar-border bg-sidebar-accent p-5"
            aria-hidden="true"
          >
            <div className="flex items-center gap-2">
              <OriginBadge origin="document" label={dict.trace.fromCourse} />
              <span className="inline-flex h-6 items-center rounded-full border border-[#7fb0ff]/40 px-2 text-xs font-medium text-[#7fb0ff] tabular-nums">
                {format(dict.trace.page, { n: 12 })}
              </span>
            </div>
            <div className="mt-4 space-y-2">
              <span className="block h-2 w-11/12 rounded-full bg-white/25" />
              <span className="block h-2 w-10/12 rounded-full bg-white/15" />
              <span className="block h-2 w-7/12 rounded-full bg-white/15" />
            </div>
          </figure>
        </div>

        <p className="text-sm text-sidebar-foreground/70">{dict.auth.registerSubtitle}</p>
      </aside>

      <div className="flex flex-col">
        <header className="flex h-16 items-center gap-2 px-4 sm:px-8">
          <Link href={`/${locale}/login`} className="rounded-lg lg:hidden">
            <Logo tone="light" />
          </Link>
          <div className="flex-1" />
          <LanguageSelector locale={locale} label={dict.topbar.language} />
          <ThemeToggle labelLight={dict.topbar.themeLight} labelDark={dict.topbar.themeDark} />
        </header>
        <main className="flex flex-1 items-center justify-center px-4 py-10 sm:px-8">
          <div className="w-full max-w-sm">{children}</div>
        </main>
        <LegalLinks locale={locale} className="px-4 pb-6 text-center text-xs text-muted-foreground sm:px-8" />
      </div>
    </div>
  );
}
