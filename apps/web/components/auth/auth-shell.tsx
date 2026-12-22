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
 * Two-panel frame for sign-in pages. The left page of the notebook repeats the
 * product promise: the tagline gets one highlighter stroke on load, and a sample
 * block shows the two inks of a summary, course (pen) and AI supplement (pencil).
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
      <aside className="relative hidden flex-col justify-between overflow-hidden border-e-2 border-foreground/85 bg-sidebar p-10 ps-16 lg:flex">
        <span aria-hidden="true" className="absolute inset-y-0 start-10 w-[1.5px] bg-margin/60" />
        <Link
          href={`/${locale}/login`}
          className="w-fit rounded-md focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          <Logo />
        </Link>

        <div className="max-w-md">
          <p className="font-heading text-[2.1rem] leading-[1.15] font-bold tracking-tight text-balance text-foreground">
            <span className="highlight highlight-sweep">{dict.auth.brandLine}</span>
          </p>
          <figure
            className="mt-10 -rotate-1 rounded-md border border-border bg-card p-5 shadow-[4px_4px_0_var(--grid)]"
            aria-hidden="true"
          >
            <div className="border-s-[3px] border-origin-course ps-3">
              <div className="flex items-center gap-2">
                <OriginBadge origin="document" label={dict.trace.fromCourse} />
                <span className="inline-flex h-6 items-center rounded-[4px] border-[1.5px] border-origin-course bg-highlight px-2 text-xs font-semibold text-on-highlight tabular-nums">
                  {format(dict.trace.page, { n: 12 })}
                </span>
              </div>
              <div className="mt-3 space-y-2">
                <span className="block h-1.5 w-11/12 rounded-full bg-origin-course/70" />
                <span className="block h-1.5 w-9/12 rounded-full bg-origin-course/45" />
              </div>
            </div>
            <div className="mt-5 border-s-[3px] border-dashed border-origin-ai/70 ps-3">
              <OriginBadge origin="ai_supplement" label={dict.trace.aiSupplement} />
              <div className="mt-3 space-y-2">
                <span className="block h-1.5 w-10/12 rounded-full bg-origin-ai/35" />
                <span className="block h-1.5 w-6/12 rounded-full bg-origin-ai/25" />
              </div>
            </div>
          </figure>
        </div>

        <p className="text-sm text-muted-foreground">{dict.auth.registerSubtitle}</p>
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
        <LegalLinks
          locale={locale}
          className="px-4 pb-6 text-center text-xs text-muted-foreground sm:px-8"
        />
      </div>
    </div>
  );
}
