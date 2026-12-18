"use client";

import { useState } from "react";
import Link from "next/link";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import type { DueCard, DueOut } from "@/lib/revision";
import { CardDeck } from "@/components/revision/card-deck";

/** One session over the due cards of every course; each card names its course. */
export function TodaySession({
  dict,
  locale,
  initial,
}: {
  dict: Dictionary;
  locale: string;
  initial: DueOut;
}) {
  const t = dict.revision;
  const [cards, setCards] = useState<DueCard[]>(initial.cards);
  const more = initial.total - initial.cards.length;
  return (
    <div className="flex flex-col gap-3">
      <CardDeck
        dict={dict}
        locale={locale}
        cards={cards}
        showAllMode={false}
        language={(c) => c.language}
        onChange={(card) => setCards((all) => all.map((c) => (c.id === card.id ? card : c)))}
        context={(card) => (
          <p className="flex flex-wrap items-baseline gap-x-3 text-sm text-muted-foreground">
            <span dir="auto" lang={card.language}>
              {format(t.fromCourse, { title: card.summary_title })}
            </span>
            <Link
              href={`/${locale}/summaries/${card.summary_id}#revision-title`}
              className="text-primary underline-offset-4 hover:underline"
            >
              {t.openSummary}
            </Link>
          </p>
        )}
      />
      {more > 0 && (
        <p className="text-sm text-muted-foreground">{format(t.todayMore, { n: more })}</p>
      )}
      {initial.personal_schedule ? (
        <p className="text-sm text-muted-foreground">{t.schedulePersonal}</p>
      ) : (
        initial.reviews_until_personal > 0 && (
          <p className="max-w-[70ch] text-sm text-muted-foreground">
            {format(t.scheduleAverage, { n: initial.reviews_until_personal })}
          </p>
        )
      )}
    </div>
  );
}
