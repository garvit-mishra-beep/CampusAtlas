import { afterEach, describe, expect, it, vi } from "vitest";
import { report, setTelemetrySink, toEndpoint, type EnrichedEvent } from "@/lib/observability/reporter";

afterEach(() => setTelemetrySink(null));

describe("toEndpoint", () => {
  it("reduces a path to its leading segment so ids never leak", () => {
    expect(toEndpoint("/chat")).toBe("/chat");
    expect(toEndpoint("/documents/abc-123/versions/9")).toBe("/documents");
    expect(toEndpoint("/answers/xyz?x=1")).toBe("/answers");
    expect(toEndpoint("/")).toBe("/");
  });
});

describe("report", () => {
  it("enriches events with a timestamp, route, and session and forwards to the sink", () => {
    const events: EnrichedEvent[] = [];
    setTelemetrySink((e) => events.push(e));

    report({ type: "api-failure", endpoint: "/chat", status: 503, kind: "unavailable" });

    expect(events).toHaveLength(1);
    const [e] = events;
    expect(e.event).toEqual({ type: "api-failure", endpoint: "/chat", status: 503, kind: "unavailable" });
    expect(typeof e.ts).toBe("number");
    expect(typeof e.session).toBe("string");
  });

  it("carries no PII — only metric/status/route shapes are representable", () => {
    const spy = vi.fn();
    setTelemetrySink(spy);
    // The event union has no field for question text, answer content, or actor id.
    report({ type: "web-vital", name: "LCP", value: 1.23, rating: "good" });
    expect(spy).toHaveBeenCalledOnce();
    const enriched = spy.mock.calls[0][0] as EnrichedEvent;
    expect(JSON.stringify(enriched)).not.toContain("actor");
  });
});
