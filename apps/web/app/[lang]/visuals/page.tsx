import type { Metadata } from "next";
import Link from "next/link";
import { ChevronRight, Network, Workflow } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { getDictionary, getLocale } from "@/i18n/dictionaries";
import type { VisualListItem } from "@/lib/visuals";
import { serverGet } from "@/lib/server-api";
import { PageBody, SignedInShell } from "@/components/layout/signed-in-shell";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  const dict = await getDictionary();
  return { title: `${dict.visuals.listTitle} · ${dict.meta.title}` };
}

export default async function VisualsPage() {
  const [dict, locale] = await Promise.all([getDictionary(), getLocale()]);
  return (
    <SignedInShell dict={dict} locale={locale} activeKey="visual">
      <PageBody>
        <header>
          <h1 className="text-3xl font-semibold tracking-tight">{dict.visuals.listTitle}</h1>
          <p className="mt-2 text-muted-foreground">{dict.visuals.listIntro}</p>
        </header>
        <Visuals dict={dict} locale={locale} />
      </PageBody>
    </SignedInShell>
  );
}

async function Visuals({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const t = dict.visuals;
  const items = (await serverGet<VisualListItem[]>("/visuals", locale)) ?? [];
  if (items.length === 0) {
    return (
      <section className="flex max-w-2xl flex-col items-start gap-3">
        <Workflow className="size-6 text-origin-ai" aria-hidden="true" />
        <h2 className="text-xl font-semibold">{t.emptyTitle}</h2>
        <p className="text-muted-foreground">{t.emptyBody}</p>
        <Link href={`/${locale}/summaries`} className={cn(buttonVariants(), "mt-2")}>
          {t.emptyAction}
        </Link>
      </section>
    );
  }
  const groups = [
    { id: "diagrams", title: t.title, kind: "diagram" as const, Icon: Workflow },
    { id: "mind-maps", title: t.mindmap, kind: "mind_map" as const, Icon: Network },
  ];
  return (
    <div className="flex flex-col gap-8">
      {groups.map(({ id, title, kind, Icon }) => {
        const list = items.filter((i) => i.kind === kind);
        if (list.length === 0) return null;
        return (
          <section key={id} id={id} aria-labelledby={`${id}-title`} className="flex flex-col gap-3">
            <h2 id={`${id}-title`} className="flex items-center gap-2 text-lg font-semibold">
              <Icon className="size-5 text-origin-ai" aria-hidden="true" />
              {kind === "diagram" ? t.diagram : t.mindmap}
            </h2>
            <ul className="flex flex-col divide-y rounded-2xl border bg-card" aria-label={title}>
              {list.map((v) => (
                <li key={v.id}>
                  <Link
                    href={`/${locale}/summaries/${v.summary_id}#visuals-title`}
                    className="flex items-center gap-4 px-5 py-4 hover:bg-muted/40"
                  >
                    <div className="min-w-0 flex-1">
                      <p dir="auto" lang={v.language} className="truncate font-medium">
                        {v.title || (kind === "diagram" ? t.diagram : t.mindmap)}
                      </p>
                      <p
                        dir="auto"
                        lang={v.language}
                        className="mt-0.5 truncate text-sm text-muted-foreground"
                      >
                        {v.summary_title}
                      </p>
                    </div>
                    <ChevronRight
                      className="size-4 shrink-0 text-muted-foreground rtl:rotate-180"
                      aria-hidden="true"
                    />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
