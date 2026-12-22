import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";

type AuthErrors = Dictionary["auth"]["errors"];

/** Turn an API error code into a sentence in the interface language. */
export function authErrorMessage(errors: AuthErrors, code: string, retryAfter?: number): string {
  if (code === "too_many_attempts") {
    return format(errors.too_many_attempts, {
      minutes: Math.max(1, Math.ceil((retryAfter ?? 60) / 60)),
    });
  }
  return code in errors ? errors[code as keyof AuthErrors] : errors.unknown;
}
