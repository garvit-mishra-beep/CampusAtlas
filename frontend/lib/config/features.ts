/**
 * Feature-flag foundation. The backend owns the source of truth per tenant; the
 * client renders honestly (never shows a control it can't use) but never *trusts*
 * the client — every API call is still authorised server-side.
 *
 * Until a flags endpoint is consumed, flags resolve from build-time defaults.
 * `useFeature()` (lib/hooks) reads this map; swapping in a server-driven set later
 * requires no call-site changes.
 */

export type FeatureFlag =
  | "streaming" // /chat/stream progressive answer composition
  | "translation" // EN / HI / Hinglish response language
  | "explain-mode" // "explain this rule" response mode
  | "simplify-mode" // "simplify language" response mode
  | "bookmarks" // client-side saved answers
  | "command-bar"; // ⌘K unified query/navigate

export type FeatureFlags = Record<FeatureFlag, boolean>;

export const DEFAULT_FLAGS: FeatureFlags = {
  streaming: true,
  translation: true,
  "explain-mode": true,
  "simplify-mode": true,
  bookmarks: true,
  "command-bar": true,
};

export function resolveFlags(overrides?: Partial<FeatureFlags>): FeatureFlags {
  return { ...DEFAULT_FLAGS, ...overrides };
}
