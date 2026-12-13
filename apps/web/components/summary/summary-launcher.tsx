"use client";

import { useEffect, useId, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronRight, ShieldAlert, Sparkles } from "lucide-react";
import { LANGUAGES, type LanguageCode } from "@ai-study/shared";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiGet, apiPost } from "@/lib/api";
import {
  LENGTHS,
  LEVELS,
  type AIStatus,
  type SummaryDetail,
  type SummaryItem,
  type SummaryLength,
  type SummaryLevel,
} from "@/lib/summaries";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { summaryError } from "./summary-view";

/**
 * "Generate the summary" on a ready document: settings (spec §6.2), the test-mode
 * consent when the provider may reuse data, the daily quota, and earlier summaries.
 */
export function SummaryLauncher({
  dict,
  locale,
  documentId,
  documentLanguage,
}: {
  dict: Dictionary;
  locale: LanguageCode;
  documentId: string;
  documentLanguage: LanguageCode | null;
}) {
  const t = dict.summary;
  const router = useRouter();
  const ids = useId();
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [existing, setExisting] = useState<SummaryItem[]>([]);
  const [language, setLanguage] = useState<LanguageCode>(documentLanguage ?? locale);
  const [level, setLevel] = useState<SummaryLevel>("normal");
  const [length, setLength] = useState<SummaryLength>("medium");
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiGet<AIStatus>("/ai/status").then((r) => r.ok && setStatus(r.data));
    void apiGet<SummaryItem[]>(`/documents/${documentId}/summaries`).then(
      (r) => r.ok && setExisting(r.data),
    );
  }, [documentId]);

  async function generate(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const r = await apiPost<SummaryDetail>(`/documents/${documentId}/summaries`, {
      language,
      level,
      length,
      accept_data_use: consent,
    });
    if (r.ok) router.push(`/${locale}/summaries/${r.data.id}`);
    else {
      setBusy(false);
      setError(summaryError(t, r.code));
    }
  }

  const names = new Intl.DisplayNames([locale], { type: "language" });
  const needsConsent = status?.may_use_data ?? false;
  const quotaLeft = status ? status.daily_limit - status.used_today : 1;

  return (
    <section
      aria-labelledby={`${ids}-title`}
      className="flex flex-col gap-5 rounded-2xl border bg-card p-5 sm:p-6"
    >
      <div className="flex flex-col gap-1">
        <h2 id={`${ids}-title`} className="flex items-center gap-2 text-lg font-semibold">
          <Sparkles className="size-5 text-origin-ai" aria-hidden="true" />
          {t.title}
        </h2>
        <p className="max-w-[65ch] text-sm text-muted-foreground">{t.launcherIntro}</p>
      </div>

      {existing.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-medium">{t.existing}</h3>
          <ul className="flex flex-col divide-y rounded-xl border">
            {existing.map((s) => (
              <li key={s.id}>
                <Link
                  href={`/${locale}/summaries/${s.id}`}
                  className="flex items-center gap-3 px-4 py-2.5 text-sm hover:bg-muted/50"
                >
                  <span className="min-w-0 flex-1 truncate" dir="auto">
                    {s.title || names.of(s.language)}
                  </span>
                  <span className="text-muted-foreground">
                    {names.of(s.language)}, {t.levels[s.level]}, {t.lengths[s.length]}
                  </span>
                  <span
                    className={cn(
                      "rounded-md px-1.5 py-0.5 text-xs",
                      s.status === "done" && "bg-success/15 text-success",
                      s.status === "failed" && "bg-destructive/10 text-destructive",
                      (s.status === "pending" || s.status === "running") && "bg-muted",
                    )}
                  >
                    {t.status[s.status]}
                  </span>
                  <ChevronRight
                    className="size-4 text-muted-foreground rtl:rotate-180"
                    aria-hidden="true"
                  />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {status && !status.configured ? (
        <p className="rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm">
          {t.notConfigured}
        </p>
      ) : (
        <form onSubmit={generate} className="flex flex-col gap-5">
          <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
            <label className="flex w-full flex-col gap-1.5 text-sm font-medium sm:w-56">
              {t.outputLanguage}
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                className="h-9 rounded-lg border bg-background px-2.5 font-normal focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name}
                  </option>
                ))}
              </select>
            </label>
            <Choice
              legend={t.level}
              name={`${ids}-level`}
              options={LEVELS.map((v) => ({ value: v, label: t.levels[v] }))}
              value={level}
              onChange={setLevel}
            />
            <Choice
              legend={t.length}
              name={`${ids}-length`}
              options={LENGTHS.map((v) => ({ value: v, label: t.lengths[v] }))}
              value={length}
              onChange={setLength}
            />
          </div>

          {status?.is_mock && (
            <p className="rounded-xl border border-warning/40 bg-warning/10 p-4 text-sm">
              {t.mockNotice}
            </p>
          )}

          {needsConsent && (
            <div className="flex flex-col gap-3 rounded-xl border border-warning/50 bg-warning/10 p-4 text-sm">
              <p className="flex items-center gap-2 font-semibold">
                <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                {t.consentTitle}
              </p>
              <p className="max-w-[70ch]">{t.consentBody}</p>
              <label className="flex items-start gap-2.5 font-medium">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 size-4 accent-primary"
                />
                {t.consentCheck}
              </label>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button
              type="submit"
              disabled={busy || !status || (needsConsent && !consent)}
              className="min-w-44"
            >
              <Sparkles aria-hidden="true" />
              {busy ? t.sending : t.generate}
            </Button>
            {!status && (
              <p aria-live="polite" className="text-xs text-muted-foreground">
                {t.checkingAi}
              </p>
            )}
            {status && (
              <p
                className={cn(
                  "text-xs",
                  quotaLeft <= 0 ? "text-destructive" : "text-muted-foreground",
                )}
              >
                {format(t.quota, { used: status.used_today, limit: status.daily_limit })}
              </p>
            )}
          </div>
          {!status?.is_mock && <p className="text-xs text-muted-foreground">{t.dataNote}</p>}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
        </form>
      )}
    </section>
  );
}

function Choice<T extends string>({
  legend,
  name,
  options,
  value,
  onChange,
}: {
  legend: string;
  name: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className="flex flex-col gap-1.5">
      <legend className="mb-1.5 text-sm font-medium">{legend}</legend>
      <div className="inline-flex w-fit rounded-lg border bg-muted/40 p-0.5">
        {options.map((o) => (
          <label
            key={o.value}
            className={cn(
              "cursor-pointer rounded-md px-3 py-1.5 text-sm whitespace-nowrap transition-colors has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
              value === o.value
                ? "bg-background font-medium shadow-sm"
                : "text-muted-foreground hover:text-foreground",
            )}
          >
            <input
              type="radio"
              name={name}
              value={o.value}
              checked={value === o.value}
              onChange={() => onChange(o.value)}
              className="sr-only"
            />
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
