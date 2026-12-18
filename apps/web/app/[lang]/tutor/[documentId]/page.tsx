import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { DocumentDetail } from "@/lib/library";
import type { TutorTurn } from "@/lib/tutor";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { TutorChat } from "@/components/tutor/tutor-chat";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.tutor.title} · ${dict.meta.title}` };
}

export default async function TutorDocumentPage({
  params,
}: PageProps<"/[lang]/tutor/[documentId]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="tutor">
      <PageBody wide>
        <Chat dict={dict} locale={locale} params={params} />
      </PageBody>
    </SignedInShell>
  );
}

async function Chat({
  dict,
  locale,
  params,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  params: Promise<{ documentId: string }>;
}) {
  const id = encodeURIComponent((await params).documentId);
  const [doc, turns] = await Promise.all([
    serverGet<DocumentDetail>(`/documents/${id}`, locale),
    serverGet<TutorTurn[]>(`/documents/${id}/tutor`, locale),
  ]);
  if (!doc) return <p className="text-muted-foreground">{dict.library.documentNotFound}</p>;
  return (
    <TutorChat
      dict={dict}
      locale={locale}
      scope={{ kind: "documents", id: doc.id }}
      title={doc.filename}
      files={[{ id: doc.id, filename: doc.filename }]}
      initial={turns ?? []}
    />
  );
}
