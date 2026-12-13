/** Diagrams and mind maps of a summary (API: /summaries/{id}/visuals). */

export type MindNode = { text: string; children: MindNode[] };

export type VisualCitation = { block_id: string; page: number | null };

export type Visual = {
  id: string;
  kind: "diagram" | "mind_map";
  format: "mermaid" | "markmap";
  title: string | null;
  caption: string | null;
  source: string | null; // Mermaid code, already compiled by the server
  tree: MindNode | null;
  edited: boolean;
  citations: VisualCitation[];
};

export type VisualsState = {
  summary_id: string;
  status: "pending" | "running" | "done" | "failed" | null;
  error_code: string | null;
  items: Visual[];
  hidden: number;
};

export type VisualListItem = {
  id: string;
  kind: "diagram" | "mind_map";
  title: string | null;
  summary_id: string;
  summary_title: string;
  language: string;
  created_at: string;
};

export const MAX_NODE_TEXT = 120;

export function pagesOf(citations: VisualCitation[]): number[] {
  return [...new Set(citations.map((c) => c.page).filter((p): p is number => p !== null))].sort(
    (a, b) => a - b,
  );
}

export function countNodes(node: MindNode): number {
  return 1 + node.children.reduce((n, c) => n + countNodes(c), 0);
}
