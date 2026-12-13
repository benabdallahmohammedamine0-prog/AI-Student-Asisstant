import { useFocusEffect } from "expo-router";
import { useCallback, useEffect, useRef } from "react";
import { POLL_MS } from "./config";

/** Run `tick` every 2.5 s while `active` is true (spec §5: polling on web and mobile). */
export function usePoll(active: boolean, tick: () => Promise<void> | void) {
  const latest = useRef(tick);
  useEffect(() => {
    latest.current = tick;
  });
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => void latest.current(), POLL_MS);
    return () => clearInterval(timer);
  }, [active]);
}

/**
 * Load a screen's data when it mounts, then again each time the user comes back to it.
 * `useFocusEffect` alone is not enough: the first screen shown by `Stack.Protected`
 * right after sign-in receives no focus event. The mount load is deferred to a
 * microtask so no state is set synchronously inside the effect.
 */
export function useLoad(load: () => Promise<void> | void) {
  const skipFirstFocus = useRef(true);
  useEffect(() => {
    void Promise.resolve().then(load);
  }, [load]);
  useFocusEffect(
    useCallback(() => {
      if (skipFirstFocus.current) {
        skipFirstFocus.current = false;
        return;
      }
      void load();
    }, [load]),
  );
}
