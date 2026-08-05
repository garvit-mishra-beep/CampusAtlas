"use client";

import { useEffect } from "react";

type HotkeyHandler = (e: KeyboardEvent) => void;

/**
 * Register a global keyboard shortcut. Combos are described like "mod+k"
 * (mod = ⌘ on macOS, Ctrl elsewhere), "/", "?". Ignores keystrokes originating in
 * text inputs unless `allowInInput` is set, so shortcuts never hijack typing.
 * Never overrides browser/AT shortcuts beyond the declared combo.
 */
export function useHotkey(
  combo: string,
  handler: HotkeyHandler,
  { allowInInput = false, enabled = true }: { allowInInput?: boolean; enabled?: boolean } = {},
): void {
  useEffect(() => {
    if (!enabled) return;
    const parts = combo.toLowerCase().split("+");
    const needsMod = parts.includes("mod");
    const needsShift = parts.includes("shift");
    const key = parts[parts.length - 1];

    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inField =
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA" ||
        target?.isContentEditable;
      if (inField && !allowInInput) return;

      const modOk = needsMod ? e.metaKey || e.ctrlKey : !e.metaKey && !e.ctrlKey;
      const shiftOk = needsShift ? e.shiftKey : true;
      if (modOk && shiftOk && e.key.toLowerCase() === key) {
        handler(e);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [combo, handler, allowInInput, enabled]);
}
