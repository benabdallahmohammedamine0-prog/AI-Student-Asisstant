import { lang } from "next/root-params";
import { notFound } from "next/navigation";
import type { LanguageCode } from "@ai-study/shared";
import { isLocale } from "./config";
import type fr from "./dictionaries/fr.json";

/** Every dictionary must have exactly the shape of the French reference file. */
export type Dictionary = typeof fr;

const loaders: Record<LanguageCode, () => Promise<Dictionary>> = {
  fr: () => import("./dictionaries/fr.json").then((m) => m.default),
  ar: () => import("./dictionaries/ar.json").then((m) => m.default),
  en: () => import("./dictionaries/en.json").then((m) => m.default),
  de: () => import("./dictionaries/de.json").then((m) => m.default),
  it: () => import("./dictionaries/it.json").then((m) => m.default),
  es: () => import("./dictionaries/es.json").then((m) => m.default),
};

/** Locale of the current request, read from the `[lang]` root segment. */
export async function getLocale(): Promise<LanguageCode> {
  const locale = await lang();
  if (!isLocale(locale)) notFound();
  return locale;
}

export async function getDictionary(): Promise<Dictionary> {
  return loaders[await getLocale()]();
}
