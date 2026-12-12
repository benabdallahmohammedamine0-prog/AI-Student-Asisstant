import Link from "next/link";
import { FileUp } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { ToolList } from "./tool-list";
import { UploadButton } from "./upload-button";

/**
 * The real dashboard of a signed-in student. Course upload arrives in phase 3,
 * so every account honestly starts (and for now stays) with no course.
 */
export function DashboardHome({
  dict,
  locale,
  name,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  name: string;
}) {
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-4 py-8 sm:px-8 sm:py-10">
      <header className="max-w-2xl">
        <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-[2.5rem] sm:leading-[1.1]">
          {format(dict.hero.greeting, { name })}
        </h1>
        <p className="mt-3 max-w-[60ch] text-base leading-relaxed text-muted-foreground">
          {dict.hero.subtitle}
        </p>
      </header>

      <section
        aria-labelledby="empty-title"
        className="flex flex-col items-start gap-5 rounded-2xl border-2 border-dashed border-input bg-card p-8 sm:p-12"
      >
        <span className="grid size-12 place-items-center rounded-xl bg-accent text-primary">
          <FileUp className="size-6" aria-hidden="true" />
        </span>
        <div className="max-w-xl">
          <h2 id="empty-title" className="text-xl font-semibold tracking-tight">
            {dict.empty.title}
          </h2>
          <p className="mt-2 leading-relaxed text-muted-foreground">{dict.empty.body}</p>
        </div>
        <div className="flex flex-wrap items-start gap-x-5 gap-y-3">
          <UploadButton label={dict.hero.upload} notice={dict.hero.uploadSoon} />
          <span className="pt-3 text-sm text-muted-foreground">{dict.hero.supported}</span>
        </div>
        <Link
          href={`/${locale}/preview`}
          className="text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {dict.home.previewLink}
        </Link>
      </section>

      <ToolList dict={dict} className="lg:grid-cols-3" />
    </div>
  );
}
