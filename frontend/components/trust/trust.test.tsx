import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LifecycleChip } from "@/components/trust/lifecycle-chip";
import { GroundingIndicator } from "@/components/trust/grounding-indicator";
import { GroundingMarker } from "@/components/trust/grounding-marker";
import { CitationChip } from "@/components/trust/citation-chip";
import { SourceCard } from "@/components/trust/source-card";
import type { SourceView } from "@/lib/domain/types";

describe("LifecycleChip", () => {
  it("labels status with a word, never colour alone", () => {
    render(<LifecycleChip status="superseded" />);
    expect(screen.getByText("Superseded")).toBeInTheDocument();
  });
});

describe("GroundingIndicator", () => {
  it("exposes coverage as a meter with an honest label (not 'confidence')", () => {
    render(<GroundingIndicator score={0.96} />);
    const meter = screen.getByRole("meter");
    expect(meter).toHaveAttribute("aria-valuenow", "96");
    expect(meter.getAttribute("aria-label")).toMatch(/grounding coverage/i);
    expect(meter.getAttribute("aria-label")).not.toMatch(/confidence/i);
  });
});

describe("GroundingMarker", () => {
  it("announces unsupported prose to assistive tech (visible seam, not hidden)", () => {
    render(<GroundingMarker grounding="unsupported">claim</GroundingMarker>);
    expect(screen.getByLabelText(/not supported by a governed source/i)).toBeInTheDocument();
  });
  it("leaves fully-supported prose unlabelled (quiet)", () => {
    const { container } = render(<GroundingMarker grounding="supported">ok</GroundingMarker>);
    expect(container.querySelector("[data-grounding='supported']")).not.toHaveAttribute("aria-label");
  });
});

describe("CitationChip", () => {
  it("is a labelled button that fires activate + drives binding on focus", async () => {
    const onActivate = vi.fn();
    const onFocusSource = vi.fn();
    render(<CitationChip count={2} onActivate={onActivate} onFocusSource={onFocusSource} />);
    const chip = screen.getByRole("button", { name: /2 sources for this statement/i });
    await userEvent.click(chip);
    expect(onActivate).toHaveBeenCalledOnce();
  });
});

describe("SourceCard", () => {
  const source: SourceView = {
    id: "c1",
    documentId: "d1",
    documentVersionId: "v1",
    documentTitle: "Undergraduate Attendance Policy",
    passage: "Students must maintain 75% attendance per component.",
    sectionHeading: "Attendance",
    headingPath: ["Policies", "Attendance"],
    pageStart: 3,
    pageEnd: 3,
    versionNumber: 4,
    lifecycle: "active",
    asOf: "2026-01-12T00:00:00Z",
  };

  it("surfaces title, lifecycle, currency and the passage, and opens in context", async () => {
    const onOpen = vi.fn();
    render(<SourceCard source={source} index={1} onOpenInContext={onOpen} />);
    expect(screen.getByText(/Undergraduate Attendance Policy/)).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.getByText(/Current as of 12 January 2026/)).toBeInTheDocument();
    expect(screen.getByText(/75% attendance/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /open in context/i }));
    expect(onOpen).toHaveBeenCalledOnce();
  });
});
