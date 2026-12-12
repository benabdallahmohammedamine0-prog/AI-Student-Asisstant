import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { LoginForm } from "@/components/auth/auth-forms";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return {
    title: `${dict.auth.loginTitle} · ${dict.meta.title}`,
  };
}

export default async function Page() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    // useSearchParams() reads the URL at request time: it must sit in a Suspense boundary.
    <Suspense>
      <LoginForm t={dict.auth} locale={locale} />
    </Suspense>
  );
}
