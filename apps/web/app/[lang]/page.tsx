import { getDictionary, getLocale } from "@/i18n/dictionaries";
import { previewQuota, previewUser } from "@/lib/preview/sample-data";
import { SidebarNav } from "@/components/layout/sidebar-nav";
import { MobileNav } from "@/components/layout/mobile-nav";
import { LanguageSelector } from "@/components/layout/language-selector";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { DashboardView } from "@/components/dashboard/dashboard-view";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

export default async function DashboardPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  const sidebar = <SidebarNav dict={dict} locale={locale} quota={previewQuota} />;

  return (
    <div className="flex min-h-dvh">
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 lg:block">{sidebar}</aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b bg-background/85 px-4 backdrop-blur sm:px-8">
          <MobileNav label={dict.topbar.openMenu}>{sidebar}</MobileNav>
          <div className="flex-1" />
          <LanguageSelector locale={locale} label={dict.topbar.language} />
          <ThemeToggle labelLight={dict.topbar.themeLight} labelDark={dict.topbar.themeDark} />
          <Avatar className="ms-1 size-9" aria-label={dict.topbar.account}>
            <AvatarFallback className="bg-primary font-medium text-primary-foreground">
              {previewUser.initials}
            </AvatarFallback>
          </Avatar>
        </div>

        <main className="flex-1">
          <DashboardView dict={dict} locale={locale} />
        </main>
      </div>
    </div>
  );
}
