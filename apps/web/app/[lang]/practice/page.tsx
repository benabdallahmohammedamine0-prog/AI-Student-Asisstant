import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, Layers } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import type { RevisionListItem } from "@/lib/revision";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { MetaLine } from "@/components/library/meta-line";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.revision.listTitle} · ${dict.meta.title}` };
}

export default async function PracticePage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="practice">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.revision.listTitle}</h1>
          <p className="mt-2 text-muted-foreground">{dict.revision.listIntro}</p>
        </header>
        <Decks dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

async function Decks({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const t = dict.revision;
  const items = (await serverGet<RevisionListItem[]>("/revision", locale)) ?? [];
  if (items.length === 0) {
    return (
      <section className="flex max-w-2xl flex-col items-start gap-3">
        <Layers className="size-6 text-primary" aria-hidden="true" />
        <h2 className="text-xl font-semibold">{t.emptyTitle}</h2>
        <p className="text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${locale}/summaries`} className={cn(buttonVariants(), "mt-2")}>
          {t.emptyAction}
        </Link>
      </section>
    );
  }
  const due = items.reduce((n, item) => n + item.due_cards, 0);
  return (
    <div className="flex flex-col gap-6">
      <section
        aria-label={t.todayTitle}
        className="flex max-w-2xl flex-wrap items-center justify-between gap-4 rounded-2xl border bg-card p-5"
      >
        <div>
          <h2 className="font-semibold">{t.todayTitle}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {due > 0 ? format(t.todayBanner, { n: due }) : t.todayNone}
          </p>
        </div>
        {due > 0 && (
          <Link href={`/${locale}/practice/today`} className={buttonVariants()}>
            {t.todayStart}
          </Link>
        )}
      </section>
      <ul className="flex flex-col divide-y rounded-2xl border bg-card" aria-label={t.listTitle}>
        {items.map((item) => (
          <li key={item.quiz_id}>
            <Link
              href={`/${locale}/summaries/${item.summary_id}#revision-title`}
              className="flex items-center gap-4 px-5 py-4 hover:bg-muted/40"
            >
              <div className="min-w-0 flex-1">
                <p dir="auto" lang={item.language} className="truncate font-medium">
                  {item.summary_title}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  <MetaLine
                    locale={locale}
                    parts={[
                      format(t.listQuestions, { n: item.questions }),
                      item.best_score !== null
                        ? format(t.listBest, { score: item.best_score, total: item.questions })
                        : null,
                      format(t.listCards, { known: item.known_cards, n: item.cards }),
                      item.due_cards > 0 ? format(t.listDue, { n: item.due_cards }) : null,
                    ]}
                  />
                </p>
              </div>
              <ChevronRight
                className="size-4 shrink-0 text-muted-foreground rtl:rotate-180"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
