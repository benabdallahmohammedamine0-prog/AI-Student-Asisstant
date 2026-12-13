import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, Sparkles } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { SummaryItem } from "@/lib/summaries";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.summary.listTitle} · ${dict.meta.title}` };
}

export default async function SummariesPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="studio">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.summary.listTitle}</h1>
          <p className="mt-2 text-muted-foreground">{dict.summary.listIntro}</p>
        </header>
        <Summaries dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

async function Summaries({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const t = dict.summary;
  const items = (await serverGet<SummaryItem[]>("/summaries", locale)) ?? [];
  if (items.length === 0) {
    return (
      <section className="flex max-w-2xl flex-col items-start gap-3">
        <Sparkles className="size-6 text-origin-ai" aria-hidden="true" />
        <h2 className="text-xl font-semibold">{t.emptyTitle}</h2>
        <p className="text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${locale}/courses`} className={cn(buttonVariants(), "mt-2")}>
          {t.emptyAction}
        </Link>
      </section>
    );
  }
  const names = new Intl.DisplayNames([locale], { type: "language" });
  const date = new Intl.DateTimeFormat(locale, { day: "numeric", month: "long" });
  return (
    <ul className="flex flex-col divide-y rounded-2xl border bg-card">
      {items.map((s) => (
        <li key={s.id}>
          <Link
            href={`/${locale}/summaries/${s.id}`}
            className="flex items-center gap-4 px-5 py-4 hover:bg-muted/40"
          >
            <div className="min-w-0 flex-1">
              <p dir="auto" className="truncate font-medium">
                {s.title || s.document_filename}
              </p>
              <p className="mt-0.5 truncate text-sm text-muted-foreground">
                <bdi>{s.course_title}</bdi>
                {locale === "ar" ? "، " : ", "}
                <bdi>{names.of(s.language)}</bdi>
                {locale === "ar" ? "، " : ", "}
                <bdi>{t.levels[s.level]}</bdi>
                {locale === "ar" ? "، " : ", "}
                <bdi>{date.format(new Date(s.created_at))}</bdi>
              </p>
            </div>
            <span
              className={cn(
                "shrink-0 rounded-md px-1.5 py-0.5 text-xs",
                s.status === "done" && "bg-success/15 text-success",
                s.status === "failed" && "bg-destructive/10 text-destructive",
                (s.status === "pending" || s.status === "running") && "bg-muted",
              )}
            >
              {t.status[s.status]}
            </span>
            <ChevronRight
              className="size-4 shrink-0 text-muted-foreground rtl:rotate-180"
              aria-hidden="true"
            />
          </Link>
        </li>
      ))}
    </ul>
  );
}
