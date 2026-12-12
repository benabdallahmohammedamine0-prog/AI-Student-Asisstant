import { DEFAULT_LANGUAGE, LANGUAGE_CODES, type LanguageCode } from "@ai-study/shared";

export const locales = LANGUAGE_CODES;
export const defaultLocale: LanguageCode = DEFAULT_LANGUAGE;
export const LOCALE_COOKIE = "NEXT_LOCALE";

export function isLocale(value: string | undefined | null): value is LanguageCode {
  return !!value && (locales as readonly string[]).includes(value);
}
