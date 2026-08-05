/**
 * Formatting helpers. Dates are human and absolute ("Current as of 12 January
 * 2026"), never "recently"; numbers are locale-aware. See UX Guidelines §21.
 */

const DATE_FMT = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
});

/** Absolute, human date. Returns "" for missing/invalid input (never "Invalid Date"). */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return DATE_FMT.format(d);
}

/** "Current as of {date}" — the as-of stamp copy. */
export function asOf(iso: string | null | undefined): string {
  const d = formatDate(iso);
  return d ? `Current as of ${d}` : "Currency unknown";
}

/** Percent from a 0–1 ratio, no decimals by default. */
export function formatPercent(ratio: number, digits = 0): string {
  if (!Number.isFinite(ratio)) return "—";
  return `${(ratio * 100).toFixed(digits)}%`;
}

/** Locale-aware integer. */
export function formatCount(n: number): string {
  if (!Number.isFinite(n)) return "—";
  return new Intl.NumberFormat("en-US").format(n);
}

/** Grounding coverage as an honest label (never "confidence"). */
export function groundingLabel(score: number): "complete" | "partial" | "unsupported" {
  if (score >= 0.999) return "complete";
  if (score > 0) return "partial";
  return "unsupported";
}
