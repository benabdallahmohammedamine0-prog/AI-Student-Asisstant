import Link from "next/link";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { LEGAL, type LegalTexts } from "@/content/legal";
import { Logo } from "@/components/brand/logo";
import { LanguageSelector } from "@/components/layout/language-selector";
import { ThemeToggle } from "@/components/layout/theme-toggle";

/** Operator identity comes from the deployment, never from this code (see docs/legal.md). */
function fillLegal(text: string, legal: LegalTexts): string {
  const operator = process.env.LEGAL_OPERATOR?.trim() || legal.missing;
  const contact = process.env.LEGAL_CONTACT_EMAIL?.trim() || legal.missing;
  return text.replaceAll("{operator}", operator).replaceAll("{contact}", contact);
}

export function LegalPage({
  kind,
  dict,
  locale,
}: {
  kind: "privacy" | "terms";
  dict: Dictionary;
  locale: LanguageCode;
}) {
  const legal = LEGAL[locale];
  const doc = legal[kind];
  const other = kind === "privacy" ? "terms" : "privacy";
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex h-16 max-w-3xl items-center gap-2 px-4 sm:px-8">
        <Link href={`/${locale}`} className="rounded-lg">
          <Logo tone="light" />
        </Link>
        <div className="flex-1" />
        <LanguageSelector locale={locale} label={dict.topbar.language} />
        <ThemeToggle labelLight={dict.topbar.themeLight} labelDark={dict.topbar.themeDark} />
      </header>
      <main className="mx-auto max-w-3xl px-4 pt-8 pb-20 sm:px-8">
        <article className="max-w-[68ch]">
          <h1 className="text-3xl font-semibold tracking-tight text-balance">{doc.title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {legal.updated} · {legal.draft}
          </p>
          {doc.sections.map((section) => (
            <section key={section.heading} className="mt-9">
              <h2 className="text-lg font-semibold">{section.heading}</h2>
              {section.paragraphs.map((p) => (
                <p key={p} className="mt-3 leading-7 text-foreground/90">
                  {fillLegal(p, legal)}
                </p>
              ))}
            </section>
          ))}
          <p className="mt-12 border-t pt-6 text-sm">
            <Link
              className="font-medium text-primary underline-offset-4 hover:underline"
              href={`/${locale}/legal/${other}`}
            >
              {legal.links[other]}
            </Link>
          </p>
        </article>
      </main>
    </div>
  );
}

/** "Privacy · Terms" links for page footers. */
export function LegalLinks({ locale, className }: { locale: LanguageCode; className?: string }) {
  const legal = LEGAL[locale];
  return (
    <nav aria-label={`${legal.links.privacy}, ${legal.links.terms}`} className={className}>
      <Link className="underline-offset-4 hover:underline" href={`/${locale}/legal/privacy`}>
        {legal.links.privacy}
      </Link>
      <span aria-hidden="true"> · </span>
      <Link className="underline-offset-4 hover:underline" href={`/${locale}/legal/terms`}>
        {legal.links.terms}
      </Link>
    </nav>
  );
}

/** The sentence under the sign-up form, with both documents linked. */
export function SignUpConsent({ locale }: { locale: LanguageCode }) {
  const legal = LEGAL[locale];
  const [before, rest] = legal.consent.split("{terms}");
  const [middle, after] = rest.split("{privacy}");
  const link = "font-medium text-foreground underline underline-offset-4";
  return (
    <p className="mt-6 text-center text-xs leading-5 text-muted-foreground">
      {before}
      <Link className={link} href={`/${locale}/legal/terms`}>
        {legal.links.terms}
      </Link>
      {middle}
      <Link className={link} href={`/${locale}/legal/privacy`}>
        {legal.links.privacy}
      </Link>
      {after}
    </p>
  );
}
