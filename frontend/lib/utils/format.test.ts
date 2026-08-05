import { describe, expect, it } from "vitest";
import { asOf, formatCount, formatDate, formatPercent, groundingLabel } from "@/lib/utils/format";

describe("formatDate", () => {
  it("renders an absolute, human date", () => {
    expect(formatDate("2026-01-12T00:00:00Z")).toBe("12 January 2026");
  });
  it("returns empty string for missing/invalid input (never 'Invalid Date')", () => {
    expect(formatDate(null)).toBe("");
    expect(formatDate("not-a-date")).toBe("");
  });
});

describe("asOf", () => {
  it("prefixes a valid date", () => {
    expect(asOf("2026-01-12T00:00:00Z")).toBe("Current as of 12 January 2026");
  });
  it("is honest about unknown currency", () => {
    expect(asOf(undefined)).toBe("Currency unknown");
  });
});

describe("formatPercent", () => {
  it("converts a ratio", () => {
    expect(formatPercent(0.96)).toBe("96%");
    expect(formatPercent(1)).toBe("100%");
  });
  it("guards non-finite input", () => {
    expect(formatPercent(Number.NaN)).toBe("—");
  });
});

describe("formatCount", () => {
  it("formats with locale grouping", () => {
    expect(formatCount(12345)).toBe("12,345");
  });
});

describe("groundingLabel", () => {
  it("maps score to an honest label, never a fabricated confidence", () => {
    expect(groundingLabel(1)).toBe("complete");
    expect(groundingLabel(0.5)).toBe("partial");
    expect(groundingLabel(0)).toBe("unsupported");
  });
});
