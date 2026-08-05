"use client";

import { Toaster as Sonner } from "sonner";
import { useTheme } from "next-themes";

/**
 * Toast host (sonner). Toasts confirm what the user just did; they never steal
 * focus and are announced politely (sonner uses an aria-live region). Styled with
 * Ledger tokens so they read as part of the product, not a stock library.
 */
export function Toaster() {
  const { resolvedTheme } = useTheme();
  return (
    <Sonner
      theme={(resolvedTheme as "light" | "dark") ?? "system"}
      position="bottom-right"
      duration={4000}
      toastOptions={{
        classNames: {
          toast:
            "!bg-surface !text-fg !border !border-line !rounded-[var(--radius-lg)] !font-sans !shadow-lg",
          description: "!text-fg-muted",
          actionButton: "!bg-accent !text-fg-on-accent",
          cancelButton: "!bg-surface-hover !text-fg-muted",
        },
      }}
    />
  );
}
