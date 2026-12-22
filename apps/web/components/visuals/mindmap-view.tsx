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
  // Each label takes its own text's direction (an Arabic label inside a French map).
  return {
    content: `<span dir="auto">${escapeHtml(node.text)}</span>`,
    children: node.children.map(toMarkmap),
  };
}

// The map is wider than tall: its frame takes the height the map needs at that width.
const MIN_HEIGHT = 160;
const MAX_HEIGHT = 640;
const MAX_SCALE = 1.2;
// Below this the text is unreadable (a phone screen): keep it, and let the map be dragged.
const MIN_SCALE = 0.75;
const FIT_RATIO = 0.95; // markmap's default margin around the map

export function MindMapView({ tree, label }: { tree: MindNode; label: string }) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    let disposed = false;
    let instance: { destroy: () => void } | null = null;
    void (async () => {
      const { Markmap } = await import("markmap-view");
      const svg = svgRef.current;
      if (disposed || !svg) return;
      svg.innerHTML = "";
      const mm = Markmap.create(svg, {
        autoFit: false,
        duration: 0,
        maxWidth: 260,
        initialExpandLevel: -1,
      });
      instance = mm;
      await mm.setData(toMarkmap(tree));
      if (disposed) return;
      // A fixed tall frame left a small map in a large empty box: size it to the map.
      const { x1, x2, y1, y2 } = mm.state.rect;
      const width = svg.getBoundingClientRect().width;
      const fitScale = Math.min((width * FIT_RATIO) / Math.max(x2 - x1, 1), MAX_SCALE);
      const scale = Math.max(fitScale, MIN_SCALE);
      const height = Math.round(
        Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, ((y2 - y1) * scale) / FIT_RATIO + 24)),
      );
      svg.style.height = `${height}px`;
      if (fitScale >= MIN_SCALE) {
        await mm.fit(MAX_SCALE);
        // Opening or closing a branch later re-fits, with a short animation.
        mm.setOptions({ autoFit: true, duration: 300, maxInitialScale: MAX_SCALE });
      } else {
        // Too wide to fit legibly: readable size, root at the start, the rest a drag away.
        mm.zoom.scaleTo(mm.svg, scale);
        mm.zoom.translateTo(mm.svg, x1, (y1 + y2) / 2, [12, height / 2]);
        mm.setOptions({ duration: 300 });
      }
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
      // The tree grows from the root on the left in every interface language.
      className="h-80 w-full touch-pan-y [direction:ltr] text-foreground [&_foreignObject]:text-foreground"
    />
  );
}
