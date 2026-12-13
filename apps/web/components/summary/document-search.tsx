"use client";

import { useState } from "react";
import { LoaderCircle, Search } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiGet } from "@/lib/api";
import type { SearchHit } from "@/lib/summaries";
import { Button } from "@/components/ui/button";

/**
 * Search by meaning inside one course (BGE-M3 embeddings, spec §16 n° 3). A result
 * jumps to its page in the extracted text below.
 */
export function DocumentSearch({ dict, documentId }: { dict: Dictionary; documentId: string }) {
  const t = dict.search;
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function search(event: React.FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setBusy(true);
    setMessage(null);
    const r = await apiGet<{ results: SearchHit[] }>(
      `/documents/${documentId}/search?q=${encodeURIComponent(query.trim())}`,
    );
    setBusy(false);
    if (r.ok) {
      setHits(r.data.results);
      if (r.data.results.length === 0) setMessage(t.empty);
    } else {
      setHits(null);
      const errors = dict.summary.errors as Record<string, string>;
      setMessage(r.code === "search_not_ready" ? t.notReady : errors[r.code] || errors.unknown);
    }
  }

  function goTo(page: number) {
    document.getElementById(`page-${page}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <section aria-label={t.title} className="flex flex-col gap-3">
      <form onSubmit={search} role="search" className="flex max-w-xl gap-2">
        <label className="relative flex-1">
          <span className="sr-only">{t.title}</span>
          <Search
            className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            maxLength={300}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.placeholder}
            dir="auto"
            className="h-9 w-full rounded-lg border bg-background ps-9 pe-3 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          />
        </label>
        <Button type="submit" variant="outline" disabled={busy || query.trim().length < 2}>
          {busy && <LoaderCircle className="animate-spin" aria-hidden="true" />}
          {t.submit}
        </Button>
      </form>
      {busy && (
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {t.searching}
        </p>
      )}
      {message && <p className="text-sm text-muted-foreground">{message}</p>}
      {hits && hits.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-medium">{t.results}</h3>
          <ul className="flex flex-col gap-2">
            {hits.slice(0, 5).map((hit) => (
              <li key={hit.chunk_index}>
                <button
                  type="button"
                  onClick={() => goTo(hit.page_start)}
                  className="flex w-full flex-col gap-1 rounded-xl border bg-card px-4 py-3 text-start text-sm hover:bg-muted/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
                >
                  <span className="text-xs font-medium text-origin-course">
                    {format(t.goToPage, { n: hit.page_start })}
                  </span>
                  <span dir="auto" className="line-clamp-3 text-muted-foreground">
                    {hit.text}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
