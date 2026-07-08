import { create } from "zustand";

interface SessionState {
  token: string | null;
  user: {
    id: string;
    username: string;
    role: string;
    max_tier_level: number;
  } | null;
  login: (token: string, user: any) => void;
  logout: () => void;
  isAuthenticated: () => boolean;
  isAdmin: () => boolean;
  getMaxTierLevel: () => number;
}

export const useSessionStore = create<SessionState>((set, get) => ({
  token: null,
  user: null,
  login: (token, user) => {
    set({
      token,
      user: {
        id: user.id,
        username: user.username,
        role: user.role,
        max_tier_level: user.max_tier_level,
      },
    });
    // Persist token to sessionStorage so it survives refresh
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem("ca-token", token);
      window.sessionStorage.setItem("ca-user", JSON.stringify({
        id: user.id,
        username: user.username,
        role: user.role,
        max_tier_level: user.max_tier_level,
      }));
    }
  },
  logout: () => {
    set({ token: null, user: null });
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem("ca-token");
      window.sessionStorage.removeItem("ca-user");
    }
  },
  isAuthenticated: () => !!get().token,
  isAdmin: () => get().user?.role === "admin",
  getMaxTierLevel: () => get().user?.max_tier_level ?? 0,
}));

// Hydrate from sessionStorage on initial load (if running in browser)
if (typeof window !== "undefined") {
  const token = window.sessionStorage.getItem("ca-token");
  const userJson = window.sessionStorage.getItem("ca-user");
  if (token && userJson) {
    try {
      const user = JSON.parse(userJson);
      useSessionStore.getState().login(token, user);
    } catch (_) {
      // corrupt storage; ignore
      useSessionStore.getState().logout();
    }
  }
}