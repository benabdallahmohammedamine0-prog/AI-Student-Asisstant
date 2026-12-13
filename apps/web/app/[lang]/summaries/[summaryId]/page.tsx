import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { SummaryDetail } from "@/lib/summaries";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { SummaryView } from "@/components/summary/summary-view";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.summary.title} · ${dict.meta.title}` };
}

export default async function SummaryPage({ params }: PageProps<"/[lang]/summaries/[summaryId]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="studio">
      <PageBody wide>
        <Detail dict={dict} locale={locale} params={params} />
      </PageBody>
    </SignedInShell>
  );
}

async function Detail({
  dict,
  locale,
  params,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  params: Promise<{ summaryId: string }>;
}) {
  const id = encodeURIComponent((await params).summaryId);
  const summary = await serverGet<SummaryDetail>(`/summaries/${id}`, locale);
  if (!summary) return <p className="text-muted-foreground">{dict.summary.notFound}</p>;
  return <SummaryView dict={dict} locale={locale} initial={summary} />;
}
