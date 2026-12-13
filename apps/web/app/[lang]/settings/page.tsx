import type { Metadata } from "next";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { requireUser } from "@/lib/auth";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { DeleteAccount } from "@/components/settings/delete-account";
import { LegalLinks } from "@/components/legal/legal-page";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.settings.title} · ${dict.meta.title}` };
}

export default async function SettingsPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="settings">
      <PageBody>
        <h1 className="text-3xl font-semibold tracking-tight">{dict.settings.title}</h1>
        <Account dict={dict} locale={locale} />
        <section
          aria-labelledby="delete-title"
          className="flex max-w-2xl flex-col gap-4 rounded-2xl border border-destructive/30 p-6"
        >
          <div>
            <h2 id="delete-title" className="text-lg font-semibold text-destructive">
              {dict.settings.deleteTitle}
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">{dict.settings.deleteBody}</p>
          </div>
          <DeleteAccount dict={dict} locale={locale} />
        </section>
        <LegalLinks locale={locale} className="text-sm text-muted-foreground" />
      </PageBody>
    </SignedInShell>
  );
}

async function Account({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const user = await requireUser(locale);
  return (
    <section
      aria-labelledby="account-title"
      className="flex max-w-2xl flex-col gap-3 rounded-2xl border bg-card p-6"
    >
      <h2 id="account-title" className="text-lg font-semibold">
        {dict.settings.account}
      </h2>
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[10rem_1fr]">
        <dt className="text-muted-foreground">{dict.settings.email}</dt>
        <dd dir="ltr" className="text-start">
          {user.email}
        </dd>
        {user.display_name && (
          <>
            <dt className="text-muted-foreground">{dict.settings.name}</dt>
            <dd dir="auto">{user.display_name}</dd>
          </>
        )}
      </dl>
    </section>
  );
}
