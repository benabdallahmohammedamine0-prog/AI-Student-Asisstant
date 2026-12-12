/**
 * The six supported languages (spec §3.2).
 * The interface language and the summary language are chosen independently.
 */
export const LANGUAGES = [
  { code: "fr", name: "Français", englishName: "French", dir: "ltr" },
  { code: "ar", name: "العربية", englishName: "Arabic", dir: "rtl" },
  { code: "en", name: "English", englishName: "English", dir: "ltr" },
  { code: "de", name: "Deutsch", englishName: "German", dir: "ltr" },
  { code: "it", name: "Italiano", englishName: "Italian", dir: "ltr" },
  { code: "es", name: "Español", englishName: "Spanish", dir: "ltr" },
] as const;

export type LanguageCode = (typeof LANGUAGES)[number]["code"];
export type TextDirection = "ltr" | "rtl";

export const LANGUAGE_CODES: readonly LanguageCode[] = LANGUAGES.map((l) => l.code);
export const DEFAULT_LANGUAGE: LanguageCode = "fr";

export function isLanguageCode(value: string): value is LanguageCode {
  return (LANGUAGE_CODES as readonly string[]).includes(value);
}

export function directionOf(code: LanguageCode): TextDirection {
  return LANGUAGES.find((l) => l.code === code)?.dir ?? "ltr";
}
