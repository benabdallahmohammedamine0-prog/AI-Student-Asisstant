"use client";

import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Menu, X } from "lucide-react";
import { Button } from "@/components/ui/button";

/**
 * Below the lg breakpoint the rail becomes a drawer opened from the top bar.
 * The drawer is portalled to <body>: the top bar uses backdrop-filter, which would
 * otherwise become the containing block of this position:fixed layer.
 */
export function MobileNav({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <div className="lg:hidden">
      <Button
        variant="ghost"
        size="icon"
        className="size-9"
        aria-label={label}
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        <Menu className="size-5" aria-hidden="true" />
      </Button>
      {open &&
        createPortal(
          <div
            className="fixed inset-0 z-50 flex lg:hidden"
            role="dialog"
            aria-modal="true"
            aria-label={label}
          >
            <button
              type="button"
              aria-label="×"
              className="absolute inset-0 bg-black/40"
              onClick={() => setOpen(false)}
            />
            <div className="relative h-full w-72 max-w-[85vw]">
              {children}
              <Button
                variant="ghost"
                size="icon"
                aria-label="×"
                className="absolute end-3 top-5 size-8 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground"
                onClick={() => setOpen(false)}
              >
                <X className="size-4" aria-hidden="true" />
              </Button>
            </div>
          </div>,
          document.body,
        )}
    </div>
  );
}
