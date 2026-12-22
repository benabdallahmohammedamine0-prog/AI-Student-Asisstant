"use client";

import "@xyflow/react/dist/style.css";
import { useMemo, useState } from "react";
import { Background, Controls, type Edge, type Node, Position, ReactFlow } from "@xyflow/react";
import { Plus, Trash2 } from "lucide-react";
import { MAX_NODE_TEXT, type MindNode, countNodes } from "@/lib/visuals";
import { Button } from "@/components/ui/button";

export type EditorLabels = {
  editHint: string;
  nodeText: string;
  addChild: string;
  removeNode: string;
  save: string;
  cancel: string;
  saving: string;
  limits: string;
};

const MAX_NODES = 100;
const MAX_DEPTH = 5;
const X_STEP = 250;
const Y_STEP = 56;

// Node ids are paths: "0" is the root, "0.2.1" its 3rd child's 2nd child.
function at(tree: MindNode, path: string): MindNode {
  return path
    .split(".")
    .slice(1)
    .reduce((node, i) => node.children[Number(i)], tree);
}

function update(
  tree: MindNode,
  path: string,
  change: (node: MindNode) => MindNode | null,
): MindNode {
  const walk = (node: MindNode, rest: number[]): MindNode | null => {
    if (rest.length === 0) return change(node);
    const [head, ...tail] = rest;
    const children = node.children
      .map((child, i) => (i === head ? walk(child, tail) : child))
      .filter((c): c is MindNode => c !== null);
    return { ...node, children };
  };
  return walk(tree, path.split(".").slice(1).map(Number)) ?? tree;
}

/** Tidy tree layout: leaves stacked vertically, parents centred on their children. */
function layout(tree: MindNode, selected: string | null) {
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  let row = 0;
  const place = (node: MindNode, path: string, depth: number): number => {
    const ys = node.children.map((child, i) => {
      const childPath = `${path}.${i}`;
      edges.push({
        id: `${path}-${childPath}`,
        source: path,
        target: childPath,
        type: "smoothstep",
      });
      return place(child, childPath, depth + 1);
    });
    const y = ys.length ? (ys[0] + ys[ys.length - 1]) / 2 : row++ * Y_STEP;
    nodes.push({
      id: path,
      position: { x: depth * X_STEP, y },
      data: { label: node.text },
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      selected: path === selected,
      className:
        "!w-56 !rounded-lg !border !bg-card !px-3 !py-1.5 !text-start !text-sm !text-card-foreground " +
        (depth === 0 ? "!font-semibold " : "") +
        (path === selected ? "!border-primary !ring-2 !ring-primary/40" : ""),
    });
    return y;
  };
  place(tree, "0", 0);
  return { nodes, edges };
}

export function MindMapEditor({
  initial,
  labels,
  onSave,
  onCancel,
}: {
  initial: MindNode;
  labels: EditorLabels;
  onSave: (tree: MindNode) => Promise<boolean>;
  onCancel: () => void;
}) {
  const [tree, setTree] = useState<MindNode>(initial);
  const [selected, setSelected] = useState<string>("0");
  const [busy, setBusy] = useState(false);
  const { nodes, edges } = useMemo(() => layout(tree, selected), [tree, selected]);
  const current = at(tree, selected);
  const depth = selected.split(".").length - 1;
  const total = countNodes(tree);
  const canSave = (function valid(node: MindNode): boolean {
    return node.text.trim().length > 0 && node.children.every(valid);
  })(tree);

  function addChild() {
    if (total >= MAX_NODES || depth >= MAX_DEPTH) return;
    const index = current.children.length;
    setTree((t) =>
      update(t, selected, (n) => ({
        ...n,
        children: [...n.children, { text: "…", children: [] }],
      })),
    );
    setSelected(`${selected}.${index}`);
  }

  function remove() {
    if (selected === "0") return;
    const parent = selected.split(".").slice(0, -1).join(".");
    setTree((t) => update(t, selected, () => null));
    setSelected(parent);
  }

  async function save() {
    setBusy(true);
    const ok = await onSave(tree);
    setBusy(false);
    if (ok) onCancel();
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{labels.editHint}</p>
      <div dir="ltr" className="h-[28rem] overflow-hidden rounded-xl border bg-background">
        <ReactFlow
          key={total} // re-fit the view when an idea is added or removed
          nodes={nodes}
          edges={edges}
          onNodeClick={(_, node) => setSelected(node.id)}
          nodesDraggable={false}
          nodesConnectable={false}
          fitView
          minZoom={0.2}
          proOptions={{ hideAttribution: true }}
        >
          <Background gap={24} />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-64 flex-1 flex-col gap-1.5 text-sm font-medium">
          {labels.nodeText}
          <input
            value={current.text}
            maxLength={MAX_NODE_TEXT}
            dir="auto"
            onChange={(e) =>
              setTree((t) => update(t, selected, (n) => ({ ...n, text: e.target.value })))
            }
            className="h-9 rounded-lg border bg-background px-3 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          />
        </label>
        <Button
          type="button"
          variant="outline"
          onClick={addChild}
          disabled={total >= MAX_NODES || depth >= MAX_DEPTH}
        >
          <Plus aria-hidden="true" />
          {labels.addChild}
        </Button>
        <Button type="button" variant="outline" onClick={remove} disabled={selected === "0"}>
          <Trash2 aria-hidden="true" />
          {labels.removeNode}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{labels.limits}</p>
      <div className="flex gap-2">
        <Button type="button" onClick={save} disabled={busy || !canSave}>
          {busy ? labels.saving : labels.save}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          {labels.cancel}
        </Button>
      </div>
    </div>
  );
}
