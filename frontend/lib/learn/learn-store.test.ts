import { beforeEach, describe, expect, it } from "vitest";
import { useLearnStore, type LearnEntry } from "@/lib/learn/learn-store";
import type { AnswerView } from "@/lib/domain/types";

function entry(id: string, concept: string): LearnEntry {
  const answer: AnswerView = {
    id,
    query: concept,
    refused: false,
    language: "en",
    mode: "explain",
    answerText: "explanation",
    sources: [],
    groundingScore: 1,
    createdAt: new Date().toISOString(),
  };
  return { id, concept, answer, createdAt: answer.createdAt };
}

describe("learn store", () => {
  beforeEach(() => useLearnStore.getState().clear());

  it("records studied concepts most-recent-first and re-opens them", () => {
    const s = useLearnStore.getState();
    s.addEntry(entry("1", "probation"));
    s.addEntry(entry("2", "attendance"));
    expect(useLearnStore.getState().order).toEqual(["2", "1"]);
    expect(useLearnStore.getState().getEntry("1")?.concept).toBe("probation");
  });

  it("de-duplicates the same entry id (re-studying moves it to front)", () => {
    const s = useLearnStore.getState();
    s.addEntry(entry("1", "probation"));
    s.addEntry(entry("2", "attendance"));
    s.addEntry(entry("1", "probation"));
    expect(useLearnStore.getState().order).toEqual(["1", "2"]);
  });

  it("removes an entry", () => {
    const s = useLearnStore.getState();
    s.addEntry(entry("1", "probation"));
    s.removeEntry("1");
    expect(useLearnStore.getState().getEntry("1")).toBeUndefined();
    expect(useLearnStore.getState().order).not.toContain("1");
  });
});
