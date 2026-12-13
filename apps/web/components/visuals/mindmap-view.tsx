"use client";

import { useEffect, useRef } from "react";
import type { MindNode } from "@/lib/visuals";

type PureNode = { content: string; children: PureNode[] };

// markmap renders `content` as HTML: the server stores plain text, so escape it here.
function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function toMarkmap(node: MindNode): PureNode {
  return { content: escapeHtml(node.text), children: node.children.map(toMarkmap) };
}

export function MindMapView({ tree, label }: { tree: MindNode; label: string }) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    let disposed = false;
    let instance: { destroy: () => void } | null = null;
    void (async () => {
      const { Markmap } = await import("markmap-view");
      if (disposed || !svgRef.current) return;
      svgRef.current.innerHTML = "";
      const mm = Markmap.create(
        svgRef.current,
        { autoFit: true, duration: 300, maxWidth: 260, initialExpandLevel: -1 },
        toMarkmap(tree),
      );
      instance = mm;
    })();
    return () => {
      disposed = true;
      instance?.destroy();
    };
  }, [tree]);

  return (
    <svg
      ref={svgRef}
      role="img"
      aria-label={label}
      className="h-[32rem] w-full text-foreground [&_foreignObject]:text-foreground"
    />
  );
}
