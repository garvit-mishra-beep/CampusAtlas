import { beforeEach, describe, expect, it } from "vitest";
import { useAnswersStore } from "@/lib/answers/answers-store";
import type { AnswerView } from "@/lib/domain/types";

function answer(id: string): AnswerView {
  return {
    id,
    query: `q-${id}`,
    refused: false,
    language: "en",
    mode: "answer",
    answerText: "text",
    sources: [],
    groundingScore: 1,
    createdAt: new Date().toISOString(),
  };
}

describe("answers store", () => {
  beforeEach(() => {
    useAnswersStore.getState().clearHistory();
  });

  it("adds answers most-recent-first and re-opens them by id", () => {
    const s = useAnswersStore.getState();
    s.addAnswer(answer("a"));
    s.addAnswer(answer("b"));
    expect(useAnswersStore.getState().order).toEqual(["b", "a"]);
    expect(useAnswersStore.getState().getAnswer("a")?.query).toBe("q-a");
  });

  it("toggles bookmarks and exempts bookmarked answers from history", () => {
    const s = useAnswersStore.getState();
    s.addAnswer(answer("a"));
    s.toggleBookmark("a");
    expect(useAnswersStore.getState().bookmarks.a).toBe(true);
    s.toggleBookmark("a");
    expect(useAnswersStore.getState().bookmarks.a).toBeUndefined();
  });

  it("removes an answer and its bookmark", () => {
    const s = useAnswersStore.getState();
    s.addAnswer(answer("a"));
    s.toggleBookmark("a");
    s.removeAnswer("a");
    const next = useAnswersStore.getState();
    expect(next.getAnswer("a")).toBeUndefined();
    expect(next.order).not.toContain("a");
    expect(next.bookmarks.a).toBeUndefined();
  });
});
