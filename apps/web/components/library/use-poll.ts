"use client";

import { useEffect, useState } from "react";
import { apiGet } from "@/lib/api";
import { POLL_MS } from "@/lib/library";

/**
 * Keep `initial` fresh by polling `path` every 2.5 s while `active(data)` is true
 * (spec §5: polling works on web and mobile; SSE may come later). Polling pauses
 * while the tab is hidden and stops as soon as the work is done.
 */
export function usePoll<T>(path: string, initial: T, active: (data: T) => boolean) {
  const [data, setData] = useState<T>(initial);
  const running = active(data);

  useEffect(() => {
    if (!running) return;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      if (document.hidden) return;
      const result = await apiGet<T>(path);
      if (!cancelled && result.ok) setData(result.data);
    }, POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [path, running]);

  return [data, setData] as const;
}
