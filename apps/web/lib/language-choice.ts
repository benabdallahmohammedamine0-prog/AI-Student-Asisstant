import type { LanguageCode } from "@ai-study/shared";
import { isLocale, LOCALE_COOKIE } from "@/i18n/config";
import { apiRequest } from "@/lib/api";
import type { CurrentUser } from "@/lib/auth";

/** Set when the language is picked while signed out: it wins over the account at sign-in. */
const PICKED_KEY = "language-picked";

/** Remember the language on this browser, so proxy.ts prefers it over Accept-Language. */
export function rememberLocale(code: LanguageCode) {
  document.cookie = `${LOCALE_COOKIE}=${code}; path=/; max-age=31536000; samesite=lax`;
}

/** The student picked a language: keep it here, and on the account when signed in. */
export function chooseLanguage(code: LanguageCode, signedIn: boolean) {
  rememberLocale(code);
  // Best effort: the page changes language even if the account could not be reached.
  if (signedIn) void saveLanguage(code);
  else sessionStorage.setItem(PICKED_KEY, "1");
}

function saveLanguage(code: LanguageCode) {
  // The page changes right after: the request must survive it.
  return apiRequest<CurrentUser>("PATCH", "/auth/me", { ui_language: code }, { keepalive: true });
}

/** Language to use right after signing in: the one just picked, else the account's. */
export async function languageAtSignIn(
  user: CurrentUser,
  locale: LanguageCode,
): Promise<LanguageCode> {
  const picked = sessionStorage.getItem(PICKED_KEY) !== null;
  sessionStorage.removeItem(PICKED_KEY);
  const language = picked ? locale : user.ui_language;
  if (picked && user.ui_language !== locale) await saveLanguage(locale);
  rememberLocale(language);
  return language;
}

/** The same page in another language: "/en/courses" becomes "/fr/courses". */
export function inLanguage(path: string, code: LanguageCode): string {
  const [, first, ...rest] = path.split("/");
  const [locale, query] = first.split(/(?=[?#])/, 2);
  return isLocale(locale) ? ["", `${code}${query ?? ""}`, ...rest].join("/") : path;
}
