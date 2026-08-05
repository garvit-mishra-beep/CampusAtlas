import { describe, expect, it } from "vitest";
import { mapAskResponse, parseAnswerSegments } from "@/lib/domain/map";
import type { AskResponse, Citation } from "@/lib/api/types";

function citation(over: Partial<Citation> = {}): Citation {
  return {
    chunk_id: "c1",
    document_id: "d1",
    document_version_id: "v1",
    section_path: "1",
    section_heading: "Attendance",
    heading_path: ["Policies"],
    page_start: 3,
    page_end: 3,
    document_title: "Attendance Policy",
    version_number: 4,
    ...over,
  };
}

describe("parseAnswerSegments", () => {
  it("binds [n] markers to sources and keeps prose intact", () => {
    const segs = parseAnswerSegments("Attendance must be 75% [1] each term.", 2);
    expect(segs).toEqual([
      { kind: "text", text: "Attendance must be 75% " },
      { kind: "cite", marker: 1, sourceIndex: 0 },
      { kind: "text", text: " each term." },
    ]);
  });

  it("never invents a binding for an out-of-range marker (keeps the literal)", () => {
    const segs = parseAnswerSegments("See [9].", 2);
    expect(segs).toEqual([
      { kind: "text", text: "See " },
      { kind: "text", text: "[9]" },
      { kind: "text", text: "." },
    ]);
  });
});

describe("mapAskResponse", () => {
  it("assembles a durable AnswerView from the /chat response", () => {
    const res: AskResponse = {
      query: "attendance?",
      answer: "You need 75% [1].",
      refused: false,
      language: "en",
      mode: "answer",
      citations: [citation()],
      grounding_score: 1,
      provider: "p",
      model: "m",
      prompt_version: "v1",
      prompt_tokens: 10,
      completion_tokens: 5,
      generation_ms: 100,
      retries: 0,
      fallback_reason: null,
    };
    const view = mapAskResponse(res, { id: "a1", createdAt: "2026-07-12T00:00:00Z" });
    expect(view.id).toBe("a1");
    expect(view.sources).toHaveLength(1);
    expect(view.sources[0].documentTitle).toBe("Attendance Policy");
    // /chat carries no passage text or lifecycle — must be absent, not fabricated
    expect(view.sources[0].passage).toBeUndefined();
    expect(view.sources[0].lifecycle).toBeUndefined();
  });
});
