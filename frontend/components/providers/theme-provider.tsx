"use client";

import { ThemeProvider as NextThemes } from "next-themes";

/**
 * Theme provider. Class-based dark mode (`.dark`), defaulting to the OS
 * preference, persisted per user. Light and dark are tuned independently in
 * globals.css — this only toggles which token set is live. Transitions are
 * disabled during the switch so themed surfaces don't cross-fade jarringly.
 */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return (
    <NextThemes
      attribute="class"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
    >
      {children}
    </NextThemes>
  );
}
