import type { Metadata } from "next";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { previewQuota, previewUser } from "@/lib/preview/sample-data";
import { AppShell } from "@/components/layout/app-shell";
import { DashboardView } from "@/components/dashboard/dashboard-view";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.home.previewLink} · ${dict.meta.title}` };
}

/** Public preview with clearly labelled sample data (lib/preview/sample-data.ts). */
export default async function PreviewPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <AppShell
      dict={dict}
      locale={locale}
      quota={previewQuota}
      account={
        <span
          aria-hidden="true"
          className="grid size-9 place-items-center rounded-full bg-primary text-sm font-medium text-primary-foreground"
        >
          {previewUser.initials}
        </span>
      }
    >
      <DashboardView dict={dict} locale={locale} />
    </AppShell>
  );
}
