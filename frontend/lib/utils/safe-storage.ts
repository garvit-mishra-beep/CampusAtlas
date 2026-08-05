import type { StateStorage } from "zustand/middleware";

/**
 * A storage that uses localStorage in the browser and falls back to an in-memory
 * map when it's unavailable (SSR, private mode, tests) — so persistence never
 * throws and a store degrades to session-only rather than crashing. Shared by every
 * persisted client store.
 */
export function safeStorage(): StateStorage {
  try {
    if (typeof window !== "undefined" && window.localStorage) return window.localStorage;
  } catch {
    /* access denied (private mode) */
  }
  const mem = new Map<string, string>();
  return {
    getItem: (name) => mem.get(name) ?? null,
    setItem: (name, value) => void mem.set(name, value),
    removeItem: (name) => void mem.delete(name),
  };
}
