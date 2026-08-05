"use client";

import { useState } from "react";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { makeQueryClient } from "@/lib/query/query-client";
import { makePersister } from "@/lib/query/persister";

/**
 * Provides the QueryClient with IndexedDB persistence. The client is created once
 * per app instance (via useState initialiser) so it survives re-renders but never
 * leaks between requests on the server.
 */
export function QueryProvider({ children }: { children: React.ReactNode }) {
  const [client] = useState(makeQueryClient);
  const [persister] = useState(makePersister);

  return (
    <PersistQueryClientProvider
      client={client}
      persistOptions={{ persister, maxAge: 24 * 60 * 60 * 1000 }}
    >
      {children}
    </PersistQueryClientProvider>
  );
}
