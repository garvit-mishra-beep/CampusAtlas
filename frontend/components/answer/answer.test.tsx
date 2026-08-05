import { describe, expect, it, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { AnswerCanvas } from "@/components/answer/answer-canvas";
import { useBindingStore } from "@/lib/stores/binding-store";
import type { AnswerView, SourceView } from "@/lib/domain/types";

const source: SourceView = {
  id: "src-1",
  documentId: "d1",
  documentVersionId: "v1",
  documentTitle: "Attendance Policy",
  sectionHeading: "Attendance",
  headingPath: ["Policies"],
  pageStart: 3,
  pageEnd: 3,
  versionNumber: 4,
};

const answer: AnswerView = {
  id: "a1",
  query: "attendance?",
  refused: false,
  language: "en",
  mode: "answer",
  answerText: "You must maintain 75% attendance [1].",
  sources: [source],
  groundingScore: 1,
  createdAt: "2026-07-12T00:00:00Z",
};

describe("AnswerCanvas binding", () => {
  beforeEach(() => useBindingStore.getState().clear());

  it("renders a citation chip and drives the claim→source binding on focus", () => {
    render(<AnswerCanvas answer={answer} />);
    const chip = screen.getByRole("button", { name: /Source 1: Attendance Policy/i });
    fireEvent.focus(chip);
    expect(useBindingStore.getState().focusedSourceId).toBe("src-1");
    fireEvent.blur(chip);
    expect(useBindingStore.getState().focusedSourceId).toBeNull();
  });

  it("preserves the answer prose around the marker", () => {
    render(<AnswerCanvas answer={answer} />);
    expect(screen.getByText(/You must maintain 75% attendance/)).toBeInTheDocument();
  });
});
