/**
 * API types mirrored from the backend contract (backend/app/api/v1/chat.py,
 * context.py). These are the wire shapes; feature code maps them into the
 * domain view models the Ledger UI renders (e.g. Answer, Source).
 *
 * Kept deliberately close to the server schema so a drift shows up as a type
 * error rather than a silent runtime surprise.
 */

export type Language = "en" | "hi" | "hinglish";
export type ResponseMode = "answer" | "explain" | "simplify";
export type GroundingStatus = "grounded" | "ambiguous" | "unsupported";

/** A resolved citation — a passage of a governed document version. */
export interface Citation {
  chunk_id: string;
  document_id: string;
  document_version_id: string;
  section_path: string;
  section_heading: string | null;
  heading_path: string[];
  page_start: number | null;
  page_end: number | null;
  document_title: string | null;
  version_number: number | null;
}

/** Per-sentence grounding — the honest trust signal (not a confidence guess). */
export interface SentenceGrounding {
  sentence: string;
  status: GroundingStatus;
  overlap: number;
  cited_blocks: number[];
  reason: string;
}

/** The chat request body (subset of the backend's ContextBuildRequest + chat). */
export interface AskRequest {
  query: string;
  institution_id: string;
  language?: Language;
  mode?: ResponseMode;
  as_of?: string | null;
  token_budget?: number | null;
}

/** The validated grounded answer (POST /chat). */
export interface AskResponse {
  query: string;
  answer: string;
  refused: boolean;
  language: Language;
  mode: ResponseMode;
  citations: Citation[];
  grounding_score: number;
  provider: string;
  model: string;
  prompt_version: string;
  prompt_tokens: number;
  completion_tokens: number;
  generation_ms: number;
  retries: number;
  fallback_reason: string | null;
  diagnostics?: Record<string, unknown> | null;
}
