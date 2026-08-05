import { api, streamText, type RequestOptions } from "@/lib/api/client";
import type { AskRequest, AskResponse } from "@/lib/api/types";

/**
 * Chat (grounded generation) endpoints. `/chat` is stateless single-shot — one
 * query in, one validated Answer out. There is no server-side conversation store;
 * history and "line of inquiry" are assembled client-side (see reconciliation
 * decision in memory). Admin-only /chat/explain and /chat/debug are NOT part of
 * the student surface and are intentionally omitted here.
 */

export function askQuestion(body: AskRequest, opts?: RequestOptions): Promise<AskResponse> {
  return api.post<AskResponse>("/chat", body, opts);
}

/**
 * Stream the answer text as it composes. The backend streams citation-safe plain
 * text; the caller re-fetches the fully validated AskResponse (with grounding +
 * citations) on completion so the trust furniture is always backed by the final,
 * verified payload — never inferred from partial stream chunks.
 */
export function streamAnswer(body: AskRequest, opts?: RequestOptions): AsyncGenerator<string> {
  return streamText("/chat/stream", body, opts);
}
