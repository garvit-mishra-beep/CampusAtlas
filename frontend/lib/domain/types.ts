/**
 * UI-facing domain view models — the shapes the Ledger components render. These
 * are mapped from the raw API wire types (lib/api/types) by feature code, so the
 * presentation layer speaks the product's vocabulary (Answer, Source, Claim,
 * lifecycle) rather than the backend's (chunk, block).
 */

export type Lifecycle = "active" | "superseded" | "retired" | "draft";

/** Grounding is the honest trust signal — NOT a fabricated confidence score. */
export type Grounding = "supported" | "partial" | "unsupported";

/**
 * A source: a governed document version that supports an answer. Fields that the
 * public /chat citation payload does NOT provide — the passage text, lifecycle
 * status, and effective date — are optional and only populated when enriched from
 * a document-version fetch. The card degrades honestly rather than fabricating them.
 */
export interface SourceView {
  id: string; // stable id for binding (e.g. citation chunk_id)
  documentId: string;
  documentVersionId: string;
  documentTitle: string;
  sectionHeading: string | null;
  headingPath: string[];
  pageStart: number | null;
  pageEnd: number | null;
  versionNumber: number | null;
  passage?: string; // only when enriched
  lifecycle?: Lifecycle; // only when enriched
  asOf?: string | null; // ISO effective/publication date, only when enriched
}

/** A claim: a sentence/clause of an answer bound to its supporting source(s). */
export interface ClaimView {
  id: string;
  text: string;
  grounding: Grounding;
  sourceIds: string[];
}

/**
 * The domain Answer — durable, addressable, verifiable (client-assembled and
 * persisted; the backend has no conversation store). `answerText` may contain
 * `[n]` citation markers that bind to `sources[n-1]`. `claims` is reserved for
 * explain-mode enrichment (per-sentence grounding), which /chat does not provide.
 */
export interface AnswerView {
  id: string;
  query: string;
  refused: boolean;
  language: string;
  mode: string;
  answerText: string;
  sources: SourceView[];
  groundingScore: number; // 0–1 coverage of factual sentences
  createdAt: string;
  claims?: ClaimView[];
}

const GROUNDING_FROM_STATUS: Record<string, Grounding> = {
  grounded: "supported",
  ambiguous: "partial",
  unsupported: "unsupported",
};

/** Map a backend per-sentence grounding status to the UI grounding view. */
export function groundingFromStatus(status: string): Grounding {
  return GROUNDING_FROM_STATUS[status] ?? "unsupported";
}
