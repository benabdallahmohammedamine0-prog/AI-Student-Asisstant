import { Fragment, type ReactNode } from "react";
import type { LanguageCode } from "@ai-study/shared";

/**
 * "3 PDF, 5 pages, uploaded on 13 December" — each part is isolated in <bdi> so
 * numbers, Latin words and Arabic text keep their order in a right-to-left line,
 * and Arabic gets its own comma.
 */
export function MetaLine({ locale, parts }: { locale: LanguageCode; parts: ReactNode[] }) {
  const separator = locale === "ar" ? "، " : ", ";
  const shown = parts.filter((p) => p !== null && p !== false && p !== "");
  return (
    <>
      {shown.map((part, i) => (
        <Fragment key={i}>
          {i > 0 && <span aria-hidden="true">{separator}</span>}
          <bdi>{part}</bdi>
        </Fragment>
      ))}
    </>
  );
}
