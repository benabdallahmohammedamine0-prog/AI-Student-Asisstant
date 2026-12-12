import { Suspense } from "react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { firstName, requireUser } from "@/lib/auth";
import { AppShell } from "@/components/layout/app-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { DashboardHome } from "@/components/dashboard/dashboard-home";

/**
 * Dashboard. The frame (rail, top bar) is static and prerendered; the parts that
 * depend on who is signed in stream in behind <Suspense> (Cache Components).
 * proxy.ts already sent visitors without a session cookie to the login page.
 */
export default async function DashboardPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <AppShell
      dict={dict}
      locale={locale}
      account={
        <Suspense fallback={<span className="block size-9 animate-pulse rounded-full bg-muted" />}>
          <Account dict={dict} locale={locale} />
        </Suspense>
      }
    >
      <Suspense fallback={<p className="px-8 py-10 text-muted-foreground">{dict.home.loading}</p>}>
        <Home dict={dict} locale={locale} />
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

async function Home({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const user = await requireUser(locale);
  return <DashboardHome dict={dict} locale={locale} name={firstName(user)} />;
}
