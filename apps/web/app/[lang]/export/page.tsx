import type { Metadata } from "next";
import Link from "next/link";
import { Download, FileDown } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { type ExportListItem, exportFileUrl } from "@/lib/exports";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { MetaLine } from "@/components/library/meta-line";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.exports.listTitle} · ${dict.meta.title}` };
}

export default async function ExportPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="export">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.exports.listTitle}</h1>
          <p className="mt-2 text-muted-foreground">{dict.exports.listIntro}</p>
        </header>
        <Exports dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

async function Exports({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const t = dict.exports;
  const items = (await serverGet<ExportListItem[]>("/exports", locale)) ?? [];
  if (items.length === 0) {
    return (
      <section className="flex max-w-2xl flex-col items-start gap-3">
        <FileDown className="size-6 text-primary" aria-hidden="true" />
        <h2 className="text-xl font-semibold">{t.emptyTitle}</h2>
        <p className="text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${locale}/summaries`} className={cn(buttonVariants(), "mt-2")}>
          {t.emptyAction}
        </Link>
      </section>
    );
  }
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  return (
    <ul className="flex flex-col divide-y rounded-2xl border bg-card" aria-label={t.listTitle}>
      {items.map((item) => (
        <li key={item.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
          <div className="min-w-0 flex-1">
            <Link
              href={`/${locale}/summaries/${item.summary_id}`}
              dir="auto"
              lang={item.language}
              className="block truncate font-medium hover:underline"
            >
              {item.summary_title}
            </Link>
            <p className="mt-0.5 text-sm text-muted-foreground">
              <MetaLine
                locale={locale}
                parts={[
                  t.status[item.status],
                  date.format(new Date(item.finished_at ?? item.created_at)),
                  item.page_count ? format(t.pageCount, { n: item.page_count }) : null,
                ]}
              />
            </p>
          </div>
          {item.status === "succeeded" && (
            <a
              href={exportFileUrl(item.id)}
              download
              className={cn(buttonVariants({ size: "sm" }))}
            >
              <Download aria-hidden="true" />
              {item.page_count ? format(t.downloadPages, { n: item.page_count }) : t.download}
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}
