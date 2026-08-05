"use client";

import { useTheme } from "next-themes";
import { toast } from "sonner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/auth-provider";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useHydrated } from "@/lib/hooks/use-hydrated";

/**
 * Settings — the privacy-forward account surface. Shows what CampusAtlas remembers
 * (history + bookmarks, the only retained data) and lets the user clear it. Theme
 * is chosen here too. Everything is local and user-controlled.
 */
export default function SettingsPage() {
  const { actor } = useAuth();
  const { theme, setTheme } = useTheme();
  const hydrated = useHydrated();
  const clearHistory = useAnswersStore((s) => s.clearHistory);
  const count = useAnswersStore((s) => s.order.length);

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-10">
      <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">Settings</h1>

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2 pt-4">
          {(["light", "dark", "system"] as const).map((t) => (
            <Button
              key={t}
              variant={hydrated && theme === t ? "primary" : "secondary"}
              size="sm"
              onClick={() => setTheme(t)}
            >
              {t[0].toUpperCase() + t.slice(1)}
            </Button>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Your data</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3 pt-4">
          <p className="text-sm text-fg-muted">
            CampusAtlas keeps your answer history and bookmarks on this device — nothing else. You have{" "}
            <span className="font-mono">{hydrated ? count : "…"}</span> saved{" "}
            {hydrated && count === 1 ? "answer" : "answers"}.
          </p>
          <div>
            <Button
              variant="danger"
              size="sm"
              onClick={() => {
                clearHistory();
                toast.success("History and bookmarks cleared");
              }}
            >
              Clear history &amp; bookmarks
            </Button>
          </div>
        </CardContent>
      </Card>

      <p className="text-xs text-fg-subtle">Signed in as {actor?.name}.</p>
    </div>
  );
}
