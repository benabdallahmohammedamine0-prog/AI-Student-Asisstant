"use client";

import { useRouter } from "next/navigation";
import { Check, Languages } from "lucide-react";
import { LANGUAGES, type LanguageCode } from "@ai-study/shared";
import { LOCALE_COOKIE } from "@/i18n/config";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

/** Remember an explicit choice so proxy.ts prefers it over Accept-Language. */
function rememberLocale(code: LanguageCode) {
  document.cookie = `${LOCALE_COOKIE}=${code}; path=/; max-age=31536000; samesite=lax`;
}

/** Interface language only — the summary language is chosen separately (spec §3.2). */
export function LanguageSelector({ locale, label }: { locale: LanguageCode; label: string }) {
  const router = useRouter();
  const current = LANGUAGES.find((l) => l.code === locale)!;

  function choose(code: LanguageCode) {
    rememberLocale(code);
    // Read the URL only when clicked: reading it during render would make every
    // page with a dynamic segment wait for runtime data (Cache Components).
    const { pathname, search } = window.location;
    const rest = pathname.split("/").slice(2).join("/");
    router.push(`/${code}${rest ? `/${rest}` : ""}${search}`);
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={label}
        className="inline-flex h-9 items-center gap-2 rounded-lg px-2.5 text-sm hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <Languages className="size-4" aria-hidden="true" />
        <span>{current.name}</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-44">
        {LANGUAGES.map((l) => (
          <DropdownMenuItem key={l.code} onClick={() => choose(l.code)}>
            <span lang={l.code} dir={l.dir} className="flex-1">
              {l.name}
            </span>
            {l.code === locale && <Check className="size-4" aria-hidden="true" />}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
