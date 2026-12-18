import { Suspense, type ReactNode } from "react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { firstName, requireUser } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { AppShell } from "./app-shell";
import { UserMenu } from "./user-menu";

/**
 * Frame of every signed-in page. The rail and top bar are prerendered; the avatar
 * and the page body depend on the session, so each streams in behind <Suspense>.
 */
export function SignedInShell({
  dict,
  locale,
  activeKey,
  children,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  activeKey: string;
  children: ReactNode;
}) {
  return (
    <AppShell
      dict={dict}
      locale={locale}
      activeKey={activeKey}
      signedIn
      account={
        <Suspense fallback={<span className="block size-9 animate-pulse rounded-full bg-muted" />}>
          <Account dict={dict} locale={locale} />
        </Suspense>
      }
    >
      <Suspense fallback={<p className="px-8 py-10 text-muted-foreground">{dict.home.loading}</p>}>
        {children}
      </Suspense>
    </AppShell>
  );
}

async function Account({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const user = await requireUser(locale);
  return (
    <UserMenu name={firstName(user)} email={user.email} locale={locale} labels={dict.account} />
  );
}

/** Page body width and padding shared by signed-in pages. */
export function PageBody({ children, wide }: { children: ReactNode; wide?: boolean }) {
  return (
    <div
      className={cn(
        "mx-auto flex w-full flex-col gap-8 px-4 py-8 sm:px-8 sm:py-10",
        wide ? "max-w-7xl" : "max-w-5xl",
      )}
    >
      {children}
    </div>
  );
}
