"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { LoaderCircle, Network, PenLine, RotateCcw, ShieldAlert, Workflow } from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";
import { format } from "@/i18n/format";
import { apiDelete, apiGet, apiPost, apiPut } from "@/lib/api";
import type { AIStatus } from "@/lib/summaries";
import { type MindNode, type Visual, type VisualsState, pagesOf } from "@/lib/visuals";
import { CitationChip } from "@/components/learning/citation-chip";
import { usePoll } from "@/components/library/use-poll";
import { Button } from "@/components/ui/button";

// Browser-only libraries (SVG measurement): never rendered on the server.
const MermaidDiagram = dynamic(() => import("./mermaid-diagram").then((m) => m.MermaidDiagram), {
  ssr: false,
});
const MindMapView = dynamic(() => import("./mindmap-view").then((m) => m.MindMapView), {
  ssr: false,
});
const MindMapEditor = dynamic(() => import("./mindmap-editor").then((m) => m.MindMapEditor), {
  ssr: false,
});

const generating = (s: VisualsState) => s.status === "pending" || s.status === "running";

/**
 * Diagrams (Mermaid) and mind map (markmap, edited with React Flow) of one summary.
 * Everything shown was compiled or checked by the server first (spec §4.6).
 */
export function VisualsPanel({
  dict,
  summaryId,
  language,
  onPage,
  describeError,
}: {
  dict: Dictionary;
  summaryId: string;
  language: string;
  onPage: (key: string, page: number) => void;
  describeError: (code: string | null | undefined) => string;
}) {
  const t = dict.visuals;
  const empty: VisualsState = {
    summary_id: summaryId,
    status: null,
    error_code: null,
    items: [],
    hidden: 0,
  };
  const [state, setState] = usePoll<VisualsState>(
    `/summaries/${summaryId}/visuals`,
    empty,
    generating,
  );
  const [loaded, setLoaded] = useState(false);
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void apiGet<VisualsState>(`/summaries/${summaryId}/visuals`).then((r) => {
      if (r.ok) setState(r.data);
      setLoaded(true);
    });
    void apiGet<AIStatus>("/ai/status").then((r) => {
      if (r.ok) setStatus(r.data);
    });
  }, [summaryId, setState]);

  const needsConsent = !!status?.may_use_data;

  async function generate() {
    setBusy(true);
    setError(null);
    const r = await apiPost<VisualsState>(`/summaries/${summaryId}/visuals`, {
      accept_data_use: consent,
    });
    setBusy(false);
    if (r.ok) setState(r.data);
    else setError(describeError(r.code));
  }

  async function retry() {
    setBusy(true);
    const r = await apiPost<VisualsState>(`/summaries/${summaryId}/visuals/retry`);
    setBusy(false);
    if (r.ok) setState(r.data);
    else setError(describeError(r.code));
  }

  function replace(updated: Visual) {
    setState((s) => ({ ...s, items: s.items.map((v) => (v.id === updated.id ? updated : v)) }));
  }

  const diagrams = state.items.filter((v) => v.kind === "diagram");
  const mindmap = state.items.find((v) => v.kind === "mind_map");

  return (
    <section aria-labelledby="visuals-title" className="flex flex-col gap-5 border-t pt-8">
      <header className="flex flex-col gap-1">
        <h2 id="visuals-title" className="flex items-center gap-2 text-xl font-semibold">
          <Workflow className="size-5 text-origin-ai" aria-hidden="true" />
          {t.title}
        </h2>
        <p className="max-w-[70ch] text-sm text-muted-foreground">{t.intro}</p>
      </header>

      {!loaded && (
        <LoaderCircle className="size-5 animate-spin text-muted-foreground" aria-hidden="true" />
      )}

      {loaded && state.status === null && (
        <div className="flex flex-col items-start gap-3">
          {needsConsent && (
            <div className="flex flex-col gap-3 rounded-xl border border-warning/50 bg-warning/10 p-4 text-sm">
              <p className="flex items-center gap-2 font-semibold">
                <ShieldAlert className="size-4 text-warning" aria-hidden="true" />
                {dict.summary.consentTitle}
              </p>
              <p className="max-w-[70ch]">{t.consentBody}</p>
              <label className="flex items-start gap-2.5 font-medium">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 size-4 accent-primary"
                />
                {dict.summary.consentCheck}
              </label>
            </div>
          )}
          <Button onClick={generate} disabled={busy || !status || (needsConsent && !consent)}>
            <Network aria-hidden="true" />
            {busy ? dict.summary.sending : t.generate}
          </Button>
          {status && (
            <p className="text-xs text-muted-foreground">
              {format(dict.summary.quota, { used: status.used_today, limit: status.daily_limit })}
            </p>
          )}
        </div>
      )}

      {generating(state) && (
        <p aria-live="polite" className="flex items-center gap-2 text-sm">
          <LoaderCircle className="size-4 animate-spin text-primary" aria-hidden="true" />
          {t.generating}
        </p>
      )}

      {state.status === "failed" && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-destructive/40 p-4">
          <p className="text-sm">{describeError(state.error_code)}</p>
          <Button variant="outline" size="sm" onClick={retry} disabled={busy}>
            <RotateCcw aria-hidden="true" />
            {dict.summary.retry}
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      {state.status === "done" && (
        <>
          {diagrams.map((diagram, i) => (
            <figure key={diagram.id} className="flex flex-col gap-3 rounded-2xl border bg-card p-5">
              <figcaption className="flex flex-col gap-1">
                <span dir="auto" lang={language} className="font-semibold">
                  {diagram.title || format(t.diagramN, { n: i + 1 })}
                </span>
                {diagram.caption && (
                  <span dir="auto" lang={language} className="text-sm text-muted-foreground">
                    {diagram.caption}
                  </span>
                )}
              </figcaption>
              <MermaidDiagram
                code={diagram.source ?? ""}
                label={diagram.title || t.title}
                failedLabel={t.renderFailed}
              />
              <Pages visual={diagram} labels={dict} onPage={onPage} />
            </figure>
          ))}
          {state.hidden > 0 && (
            <p className="text-sm text-muted-foreground">{format(t.hidden, { n: state.hidden })}</p>
          )}
          {mindmap?.tree && (
            <MindMapCard
              visual={mindmap}
              dict={dict}
              language={language}
              onChange={replace}
              onPage={onPage}
            />
          )}
          {!mindmap?.tree && diagrams.length === 0 && (
            <p className="text-sm text-muted-foreground">{t.nothing}</p>
          )}
        </>
      )}
    </section>
  );
}

function Pages({
  visual,
  labels,
  onPage,
}: {
  visual: Visual;
  labels: Dictionary;
  onPage: (key: string, page: number) => void;
}) {
  const pages = pagesOf(visual.citations);
  if (pages.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
      <span>{labels.visuals.basedOn}</span>
      {pages.map((page) => (
        <CitationChip
          key={page}
          label={format(labels.summary.citation, { n: page })}
          description={format(labels.summary.citationLabel, { n: page })}
          onClick={() => onPage(`${visual.id}-${page}`, page)}
        />
      ))}
    </div>
  );
}

function MindMapCard({
  visual,
  dict,
  language,
  onChange,
  onPage,
}: {
  visual: Visual;
  dict: Dictionary;
  language: string;
  onChange: (v: Visual) => void;
  onPage: (key: string, page: number) => void;
}) {
  const t = dict.visuals;
  const [editing, setEditing] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  async function save(tree: MindNode): Promise<boolean> {
    const r = await apiPut<Visual>(`/visuals/${visual.id}/tree`, { tree });
    if (r.ok) {
      onChange(r.data);
      setNote(t.saved);
      return true;
    }
    setNote(t.invalidTree);
    return false;
  }

  async function reset() {
    const r = await apiDelete<Visual>(`/visuals/${visual.id}/tree`);
    if (r.ok) onChange(r.data);
  }

  return (
    <figure className="flex flex-col gap-3 rounded-2xl border bg-card p-5">
      <figcaption className="flex flex-wrap items-center justify-between gap-2">
        <span dir="auto" lang={language} className="flex items-center gap-2 font-semibold">
          <Network className="size-4 text-origin-ai" aria-hidden="true" />
          {visual.title || t.mindmap}
          {visual.edited && (
            <span className="text-xs font-normal text-muted-foreground">{dict.summary.edited}</span>
          )}
        </span>
        {!editing && (
          <span className="flex gap-1">
            <Button variant="ghost" size="sm" onClick={() => setEditing(true)}>
              <PenLine aria-hidden="true" />
              {t.edit}
            </Button>
            {visual.edited && (
              <Button variant="ghost" size="sm" onClick={reset}>
                <RotateCcw aria-hidden="true" />
                {t.reset}
              </Button>
            )}
          </span>
        )}
      </figcaption>
      {editing ? (
        <MindMapEditor
          initial={visual.tree!}
          labels={t.editor}
          onSave={save}
          onCancel={() => setEditing(false)}
        />
      ) : (
        <div lang={language}>
          <MindMapView tree={visual.tree!} label={visual.title || t.mindmap} />
        </div>
      )}
      {note && (
        <p aria-live="polite" className="text-xs text-muted-foreground">
          {note}
        </p>
      )}
      <Pages visual={visual} labels={dict} onPage={onPage} />
    </figure>
  );
}
