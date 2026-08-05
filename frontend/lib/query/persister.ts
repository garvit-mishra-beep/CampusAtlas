import { createAsyncStoragePersister } from "@tanstack/query-async-storage-persister";
import { get, set, del } from "idb-keyval";

/**
 * IndexedDB-backed persister for the QueryClient. This is the substrate for
 * "read your own" offline behaviour and client-side answer history — the backend
 * has no conversation store, so durable answers live here (reconciliation
 * decision). Falls back to a no-op on the server / when IndexedDB is unavailable.
 */
export function makePersister() {
  const available = typeof window !== "undefined" && "indexedDB" in window;
  return createAsyncStoragePersister({
    key: "campusatlas.query-cache.v1",
    throttleTime: 1000,
    storage: available
      ? {
          getItem: (key) => get(key),
          setItem: (key, value) => set(key, value),
          removeItem: (key) => del(key),
        }
      : undefined,
  });
}
