"use client";

import { useState } from "react";
import { FileUp, Upload } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { Button } from "@/components/ui/button";
import { TracePanel } from "./trace-panel";
import { RecentCourses } from "./recent-courses";
import { ToolList } from "./tool-list";
import { previewCourses, previewTrace, previewUser } from "@/lib/preview/sample-data";

/**
 * Dashboard body. Phase 1 has no data API yet, so it renders the clearly labelled
 * preview data, with a switch to the empty state a new user would see.
 */
export function DashboardView({ dict, locale }: { dict: Dictionary; locale: LanguageCode }) {
  const [showSample, setShowSample] = useState(true);
  const [uploadNotice, setUploadNotice] = useState(false);

  const uploadButton = (
    <Button size="lg" className="h-11 px-5 text-[0.95rem]" onClick={() => setUploadNotice(true)}>
      <Upload aria-hidden="true" />
      {dict.hero.upload}
    </Button>
  );

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-10 px-4 py-8 sm:px-8 sm:py-10">
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg bg-accent px-3.5 py-2 text-sm text-accent-foreground">
        <span className="flex-1">{dict.preview.banner}</span>
        <button
          type="button"
          onClick={() => setShowSample((s) => !s)}
          className="font-medium underline underline-offset-4 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          {showSample ? dict.preview.showEmpty : dict.preview.showSample}
        </button>
      </p>

      <header className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-2xl">
          <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-[2.5rem] sm:leading-[1.1]">
            {showSample
              ? format(dict.hero.greeting, { name: previewUser.name })
              : dict.hero.greetingNew}
          </h1>
          <p className="mt-3 max-w-[60ch] text-base leading-relaxed text-muted-foreground">
            {dict.hero.subtitle}
          </p>
        </div>
        {showSample && <div className="shrink-0">{uploadButton}</div>}
      </header>

      {uploadNotice && (
        <p role="status" className="-mt-4 text-sm text-muted-foreground">
          {dict.hero.uploadSoon}
        </p>
      )}

      {showSample ? (
        <>
          <TracePanel dict={dict} trace={previewTrace} />
          <div className="grid gap-10 xl:grid-cols-[minmax(0,1fr)_20rem]">
            <RecentCourses dict={dict} locale={locale} courses={previewCourses} />
            <ToolList dict={dict} />
          </div>
        </>
      ) : (
        <>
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
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              {uploadButton}
              <span className="text-sm text-muted-foreground">{dict.hero.supported}</span>
            </div>
          </section>
          <ToolList dict={dict} />
        </>
      )}
    </div>
  );
}
