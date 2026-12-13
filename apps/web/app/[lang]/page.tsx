import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { firstName, requireUser } from "@/lib/auth";
import type { Course } from "@/lib/library";
import { serverGet } from "@/lib/server-api";
import { SignedInShell } from "@/components/layout/signed-in-shell";
import { DashboardHome } from "@/components/dashboard/dashboard-home";

/**
 * Dashboard. proxy.ts already sent visitors without a session cookie to the login
 * page; the session itself is checked by the API inside the Suspense boundary.
 */
export default async function DashboardPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="dashboard">
      <Home dict={dict} locale={locale} />
    </SignedInShell>
  );
}

async function Home({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const [user, courses] = await Promise.all([
    requireUser(locale),
    serverGet<Course[]>("/courses", locale),
  ]);
  return (
    <DashboardHome dict={dict} locale={locale} name={firstName(user)} courses={courses ?? []} />
  );
}
