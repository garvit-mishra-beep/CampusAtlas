"use client";

import { useEffect, useState } from "react";

/**
 * Subscribe to a CSS media query. SSR-safe (returns `false` until mounted). Used
 * for responsive branching that can't be expressed in CSS alone (e.g. rendering
 * the Evidence Rail as a panel vs. a peel-up sheet).
 */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(false);

  useEffect(() => {
    const mql = window.matchMedia(query);
    setMatches(mql.matches);
    const onChange = (e: MediaQueryListEvent) => setMatches(e.matches);
    mql.addEventListener("change", onChange);
    return () => mql.removeEventListener("change", onChange);
  }, [query]);

  return matches;
}

/** Convenience: true at ≥1024px (the reading-layout / sidebar threshold). */
export function useIsDesktop(): boolean {
  return useMediaQuery("(min-width: 1024px)");
}
