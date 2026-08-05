"use client";

import { useEffect, useState } from "react";

/**
 * Track network connectivity for honest offline degradation. When offline the app
 * lets users read answers they've already opened (persisted cache) but disables
 * new asks — a possibly-stale institutional answer served silently is worse than
 * an honest "not now" (PRD §19).
 */
export function useOnlineStatus(): boolean {
  const [online, setOnline] = useState(true);

  useEffect(() => {
    setOnline(navigator.onLine);
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  return online;
}
