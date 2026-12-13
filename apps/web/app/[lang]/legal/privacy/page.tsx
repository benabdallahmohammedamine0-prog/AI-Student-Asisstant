import type { Metadata } from "next";
import { LEGAL } from "@/content/legal";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { LegalPage } from "@/components/legal/legal-page";

export async function generateMetadata(): Promise<Metadata> {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return { title: `${LEGAL[locale].privacy.title} · ${dict.meta.title}` };
}

export default async function Page() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return <LegalPage kind="privacy" dict={dict} locale={locale} />;
}
