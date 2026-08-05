"use client";

import { useEffect, useState } from "react";

/**
 * Returns false on the server and the first client render, true after mount. Gate
 * content derived from client-persisted stores (answer history/bookmarks) behind
 * this so the server-rendered HTML matches the first client render — avoiding a
 * hydration mismatch — then reveal the real data.
 */
export function useHydrated(): boolean {
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => setHydrated(true), []);
  return hydrated;
}
