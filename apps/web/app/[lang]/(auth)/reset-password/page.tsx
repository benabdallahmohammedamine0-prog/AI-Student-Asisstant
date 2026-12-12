import type { Metadata } from "next";
import { Suspense } from "react";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { ResetPasswordForm } from "@/components/auth/auth-forms";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return {
    title: `${dict.auth.resetTitle} · ${dict.meta.title}`,
    // The reset token is in the URL: never leak it through the Referer header.
    referrer: "no-referrer",
  };
}

export default async function Page() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    // useSearchParams() reads the URL at request time: it must sit in a Suspense boundary.
    <Suspense>
      <ResetPasswordForm t={dict.auth} locale={locale} />
    </Suspense>
  );
}
