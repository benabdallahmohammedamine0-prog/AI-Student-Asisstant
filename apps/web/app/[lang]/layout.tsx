import type { Metadata } from "next";
import { headers } from "next/headers";
import { Bricolage_Grotesque, IBM_Plex_Sans, IBM_Plex_Sans_Arabic } from "next/font/google";
import { DirectionProvider } from "@base-ui/react/direction-provider";
import { directionOf } from "@ai-study/shared";
import { locales } from "@/i18n/config";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { NONCE_HEADER } from "@/lib/csp";
import { themeInitScript } from "@/components/layout/theme-toggle";
import "../globals.css";

// One type family drawn for both scripts, so French and Arabic share one voice.
const plex = IBM_Plex_Sans({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-plex",
});
const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-plex-arabic",
});

// Headings: a lively grotesque with a notebook-title feel. Latin only; Arabic
// headings fall back to Plex Arabic through --font-heading (globals.css).
const bricolage = Bricolage_Grotesque({
  subsets: ["latin", "latin-ext"],
  weight: ["500", "600", "700"],
  variable: "--font-bricolage",
});

// Every page is rendered per request: the CSP nonce is new each time, so no HTML shell
// can be prebuilt (its scripts would carry no nonce and be blocked). See ADR 0019.
export const instant = false;

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: dict.meta.title, description: dict.meta.description };
}

export default async function RootLayout({ children }: LayoutProps<"/[lang]">) {
  const locale = await getLocale();
  const dir = directionOf(locale);
  const nonce = (await headers()).get(NONCE_HEADER) ?? undefined;

  return (
    <html
      lang={locale}
      dir={dir}
      className={`${plex.variable} ${plexArabic.variable} ${bricolage.variable}`}
      suppressHydrationWarning // the theme script adds the "dark" class before hydration
    >
      <head>
        <script
          nonce={nonce}
          suppressHydrationWarning // browsers hide the nonce from scripts
          dangerouslySetInnerHTML={{ __html: themeInitScript }}
        />
      </head>
      <body className="min-h-dvh">
        <DirectionProvider direction={dir}>{children}</DirectionProvider>
      </body>
    </html>
  );
}
