import type { ReactNode } from "react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { SidebarNav } from "./sidebar-nav";
import { MobileNav } from "./mobile-nav";
import { LanguageSelector } from "./language-selector";
import { ThemeToggle } from "./theme-toggle";

/** Signed-in frame: paper rail, top bar, ruled content. `account` is the avatar slot. */
export function AppShell({
  dict,
  locale,
  account,
  quota,
  activeKey,
  signedIn = false,
  children,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  account: ReactNode;
  quota?: { used: number; limit: number };
  activeKey?: string;
  /** False on the public preview, which uses the same frame without an account. */
  signedIn?: boolean;
  children: ReactNode;
}) {
  const sidebar = <SidebarNav dict={dict} locale={locale} quota={quota} activeKey={activeKey} />;
  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 lg:block">{sidebar}</aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b-2 border-foreground/85 bg-background/90 px-4 backdrop-blur sm:px-8">
          <MobileNav label={dict.topbar.openMenu}>{sidebar}</MobileNav>
          <div className="flex-1" />
          <LanguageSelector locale={locale} label={dict.topbar.language} signedIn={signedIn} />
          <ThemeToggle labelLight={dict.topbar.themeLight} labelDark={dict.topbar.themeDark} />
          <div className="ms-1">{account}</div>
        </div>
        <main className="relative flex-1">
          {/* Notebook margin rule (start side, so it moves to the right in Arabic). */}
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 start-6 hidden w-[1.5px] bg-margin/55 lg:block"
          />
          {children}
        </main>
      </div>
    </div>
  );
}
