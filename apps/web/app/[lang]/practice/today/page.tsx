import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { DueOut } from "@/lib/revision";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { TodaySession } from "@/components/revision/today-session";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.revision.todayTitle} · ${dict.meta.title}` };
}

/** Today's review: the flashcards due now, from every course (FSRS, ADR 0018). */
export default async function TodayPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="practice">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.revision.todayTitle}</h1>
          <p className="mt-2 max-w-2xl text-muted-foreground">{dict.revision.todayIntro}</p>
        </header>
        <Session dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

// Fetched in its own component, like the other pages, so the shell streams first.
async function Session({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const due = (await serverGet<DueOut>("/revision/due", locale)) ?? {
    total: 0,
    cards: [],
    personal_schedule: false,
    reviews_until_personal: 0,
  };
  return <TodaySession dict={dict} locale={locale} initial={due} />;
}
