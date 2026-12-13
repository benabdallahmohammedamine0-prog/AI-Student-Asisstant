import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { DocumentDetail, PagesResponse } from "@/lib/library";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { DocumentView } from "@/components/library/document-view";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.document.title} · ${dict.meta.title}` };
}

export default async function DocumentPage({
  params,
}: PageProps<"/[lang]/documents/[documentId]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="courses">
      <PageBody>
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
  params: Promise<{ documentId: string }>;
}) {
  const id = encodeURIComponent((await params).documentId);
  const doc = await serverGet<DocumentDetail>(`/documents/${id}`, locale);
  if (!doc) return <p className="text-muted-foreground">{dict.library.documentNotFound}</p>;
  const pages =
    doc.status === "ready"
      ? await serverGet<PagesResponse>(`/documents/${id}/pages?first=1`, locale)
      : null;
  return (
    <DocumentView dict={dict} locale={locale} initial={doc} initialPages={pages?.pages ?? []} />
  );
}
