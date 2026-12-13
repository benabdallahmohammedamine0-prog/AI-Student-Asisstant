import type { Metadata } from "next";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { RegisterForm } from "@/components/auth/auth-forms";
import { SignUpConsent } from "@/components/legal/legal-page";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return {
    title: `${dict.auth.registerTitle} · ${dict.meta.title}`,
  };
}

export default async function Page() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <>
      <RegisterForm t={dict.auth} locale={locale} />
      <SignUpConsent locale={locale} />
    </>
  );
}
