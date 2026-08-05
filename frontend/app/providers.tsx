"use client";

import { ThemeProvider } from "@/components/providers/theme-provider";
import { MotionProvider } from "@/components/providers/motion-provider";
import { QueryProvider } from "@/lib/query/query-provider";
import { AuthProvider } from "@/lib/auth/auth-provider";
import { I18nProvider } from "@/lib/i18n/i18n-provider";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Toaster } from "@/components/system/toaster";
import { Observability } from "@/components/system/observability";

/**
 * App-wide client providers, composed once at the root. Order is deliberate:
 * ThemeProvider outermost (the Toaster reads the resolved theme); QueryProvider
 * and AuthProvider next (data + identity available everywhere); I18n and Motion
 * innermost. The Toaster mounts inside the theme so it stays in sync.
 */
export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <QueryProvider>
        <AuthProvider>
          <I18nProvider>
            <MotionProvider>
              <TooltipProvider delayDuration={200}>{children}</TooltipProvider>
            </MotionProvider>
          </I18nProvider>
        </AuthProvider>
      </QueryProvider>
      <Toaster />
      <Observability />
    </ThemeProvider>
  );
}
