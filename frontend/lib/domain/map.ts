import type { AskResponse, Citation } from "@/lib/api/types";
import type { AnswerView, SourceView } from "@/lib/domain/types";

/** Map a resolved citation into a source view model (metadata only; /chat carries
 *  no passage text, lifecycle, or effective date — those enrich later). */
export function mapCitation(c: Citation): SourceView {
  return {
    id: c.chunk_id,
    documentId: c.document_id,
    documentVersionId: c.document_version_id,
    documentTitle: c.document_title ?? "Untitled document",
    sectionHeading: c.section_heading,
    headingPath: c.heading_path,
    pageStart: c.page_start,
    pageEnd: c.page_end,
    versionNumber: c.version_number,
  };
}

/** Assemble a durable AnswerView from the /chat response. */
export function mapAskResponse(
  res: AskResponse,
  meta: { id: string; createdAt: string },
): AnswerView {
  return {
    id: meta.id,
    query: res.query,
    refused: res.refused,
    language: res.language,
    mode: res.mode,
    answerText: res.answer,
    sources: res.citations.map(mapCitation),
    groundingScore: res.grounding_score,
    createdAt: meta.createdAt,
  };
}

/** A run of answer text — plain prose or a citation marker bound to a source. */
export type AnswerSegment =
  | { kind: "text"; text: string }
  | { kind: "cite"; marker: number; sourceIndex: number };

const MARKER = /\[(\d{1,3})\]/g;

/**
 * Split answer text into prose runs and `[n]` citation markers, resolving each to
 * a source index (n-1). Markers with no matching source render as plain text
 * (defensive) rather than a dangling reference — never invent a binding.
 */
export function parseAnswerSegments(text: string, sourceCount: number): AnswerSegment[] {
  const segments: AnswerSegment[] = [];
  let last = 0;
  for (const m of text.matchAll(MARKER)) {
    const idx = m.index ?? 0;
    if (idx > last) segments.push({ kind: "text", text: text.slice(last, idx) });
    const marker = Number(m[1]);
    const sourceIndex = marker >= 1 && marker <= sourceCount ? marker - 1 : null;
    if (sourceIndex === null) {
      // No backing source — keep the literal token rather than a phantom chip.
      segments.push({ kind: "text", text: m[0] });
    } else {
      segments.push({ kind: "cite", marker, sourceIndex });
    }
    last = idx + m[0].length;
  }
  if (last < text.length) segments.push({ kind: "text", text: text.slice(last) });
  return segments;
}
