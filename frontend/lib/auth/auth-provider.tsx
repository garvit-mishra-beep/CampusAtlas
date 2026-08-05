"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  AUTH_STORAGE_KEY,
  type Actor,
  type AuthContextValue,
  type AuthStatus,
} from "@/lib/auth/session";
import { setActorToken } from "@/lib/auth/actor-token";

const AuthContext = createContext<AuthContextValue | null>(null);

function readStored(): Actor | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<Actor>;
    if (parsed && typeof parsed.id === "string" && typeof parsed.institutionId === "string") {
      const role = parsed.role ?? (parsed.isAdmin ? "admin" : "student");
      return {
        id: parsed.id,
        name: parsed.name ?? "Member",
        role: role,
        isAdmin: role === "admin" || role === "super_admin",
        institutionId: parsed.institutionId,
      };
    }
  } catch {
    /* corrupt storage — treat as signed out */
  }
  return null;
}

/**
 * AuthProvider — resolves the current actor and keeps the API client's
 * `X-Actor-Id` token in sync. Rehydrates from storage on mount (so a refresh
 * keeps the session) and reports `loading` until then to avoid a flash of the
 * signed-out UI.
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [actor, setActor] = useState<Actor | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  useEffect(() => {
    const stored = readStored();
    setActor(stored);
    setActorToken(stored?.id ?? null);
    setStatus(stored ? "authenticated" : "unauthenticated");
  }, []);

  const signIn = useCallback((next: Actor) => {
    setActor(next);
    setActorToken(next.id);
    setStatus("authenticated");
    try {
      window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(next));
    } catch {
      /* storage unavailable (private mode) — session stays in-memory */
    }
  }, []);

  const signOut = useCallback(() => {
    setActor(null);
    setActorToken(null);
    setStatus("unauthenticated");
    try {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
    } catch {
      /* ignore */
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ status, actor, signIn, signOut }),
    [status, actor, signIn, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>.");
  return ctx;
}
