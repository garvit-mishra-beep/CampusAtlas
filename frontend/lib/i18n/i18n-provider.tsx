"use client";

import { createContext, useContext, useMemo, useState } from "react";
import { dictionaries, type UiLocale, type UiStringKey } from "@/lib/i18n/dictionaries";

interface I18nContextValue {
  locale: UiLocale;
  setLocale: (locale: UiLocale) => void;
  t: (key: UiStringKey) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

/**
 * Minimal, type-safe i18n foundation for UI chrome. `t()` keys are checked at
 * compile time, so a missing/renamed string is a type error, not a runtime blank.
 */
export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocale] = useState<UiLocale>("en");

  const value = useMemo<I18nContextValue>(() => {
    const dict = dictionaries[locale];
    return { locale, setLocale, t: (key) => dict[key] };
  }, [locale]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useT(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useT must be used within <I18nProvider>.");
  return ctx;
}
