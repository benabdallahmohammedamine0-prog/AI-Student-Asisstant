import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { AuthShell } from "@/components/auth/auth-shell";

export default async function AuthLayout({ children }: LayoutProps<"/[lang]">) {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <AuthShell dict={dict} locale={locale}>
      {children}
    </AuthShell>
  );
}
