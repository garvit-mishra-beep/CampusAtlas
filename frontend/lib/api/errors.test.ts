import { describe, expect, it } from "vitest";
import { ApiError, kindForStatus, messageFromBody } from "@/lib/api/errors";

describe("kindForStatus", () => {
  it("maps status codes to error kinds", () => {
    expect(kindForStatus(401)).toBe("unauthorized");
    expect(kindForStatus(403)).toBe("forbidden");
    expect(kindForStatus(404)).toBe("not-found");
    expect(kindForStatus(422)).toBe("validation");
    expect(kindForStatus(503)).toBe("unavailable");
    expect(kindForStatus(500)).toBe("server");
    expect(kindForStatus(418)).toBe("unknown");
  });
});

describe("messageFromBody", () => {
  it("reads FastAPI detail", () => {
    expect(messageFromBody({ detail: "Missing X-Actor-Id header." }, "fallback")).toBe(
      "Missing X-Actor-Id header.",
    );
  });
  it("reads the error envelope", () => {
    expect(messageFromBody({ error: { code: "x", message: "nope" } }, "fallback")).toBe("nope");
  });
  it("falls back when shape is unknown", () => {
    expect(messageFromBody(42, "fallback")).toBe("fallback");
  });
});

describe("ApiError.retriable", () => {
  it("is true only for transient kinds", () => {
    expect(new ApiError({ status: 0, kind: "network", message: "x" }).retriable).toBe(true);
    expect(new ApiError({ status: 500, kind: "server", message: "x" }).retriable).toBe(true);
    expect(new ApiError({ status: 403, kind: "forbidden", message: "x" }).retriable).toBe(false);
    expect(new ApiError({ status: 404, kind: "not-found", message: "x" }).retriable).toBe(false);
  });
});
