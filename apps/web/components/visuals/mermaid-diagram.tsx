"use client";

import { useEffect, useId, useRef, useState } from "react";

/**
 * Renders a diagram the server already compiled with the same Mermaid version.
 * Same settings as the server: strict security level, no HTML labels.
 */
export function MermaidDiagram({
  code,
  label,
  failedLabel,
}: {
  code: string;
  label: string;
  failedLabel: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const mermaid = (await import("mermaid")).default;
      const dark = document.documentElement.classList.contains("dark");
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        htmlLabels: false,
        flowchart: { htmlLabels: false },
        theme: dark ? "dark" : "default",
        fontFamily: "inherit",
      });
      try {
        const { svg } = await mermaid.render(`m${id}${Date.now()}`, code);
        if (!cancelled && ref.current) ref.current.innerHTML = svg; // sanitized by Mermaid (strict)
      } catch {
        if (!cancelled) setFailed(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [code, id]);

  if (failed) return <p className="text-sm text-muted-foreground">{failedLabel}</p>;
  return (
    <div
      ref={ref}
      role="img"
      aria-label={label}
      dir="ltr"
      className="flex justify-center overflow-x-auto [&_svg]:h-auto [&_svg]:max-w-full"
    />
  );
}
