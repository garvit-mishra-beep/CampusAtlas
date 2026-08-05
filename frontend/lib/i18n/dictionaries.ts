/**
 * UI-chrome dictionaries. This is separate from *answer content* language: the
 * backend generates answers in EN / HI / Hinglish via the request `language`
 * param, whereas this governs interface labels. English is complete; other
 * locales can be added as full maps later without touching call sites.
 */

export type UiLocale = "en";

export const dictionaries = {
  en: {
    "app.name": "CampusAtlas",
    "app.tagline": "Institutional intelligence you can verify.",
    "ask.placeholder": "Ask about a policy, rule, or requirement…",
    "answer.sources": "Sources",
    "answer.showWork": "Show the work",
    "answer.copyCitation": "Copy as citation",
    "answer.notInRecord": "The university record doesn't have a governed source for this.",
    "status.active": "Active",
    "status.superseded": "Superseded",
    "status.retired": "Retired",
    "status.draft": "Draft",
    "error.generic": "Something interrupted this. You can try again.",
    "error.offline": "You're offline. You can still read answers you've already opened.",
    "auth.signIn": "Sign in",
    "auth.signOut": "Sign out",
  },
} as const;

export type UiStringKey = keyof (typeof dictionaries)["en"];
