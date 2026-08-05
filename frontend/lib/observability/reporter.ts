import { env } from "@/lib/config/env";

/**
 * Frontend observability — the client-side mirror of the backend's monitoring.
 * Reports Web Vitals, JS errors, route transitions, and API failures.
 *
 * Honesty & privacy are load-bearing here (this is a trust product):
 *  - It NEVER invents a backend endpoint. With no `NEXT_PUBLIC_TELEMETRY_URL`
 *    configured it reports to the console in development and no-ops in production.
 *  - It carries NO PII — never the user's question text, answer content, or actor
 *    id. Events are metric/route/status shaped, and API endpoints are reduced to
 *    their first path segment so document/answer ids can't leak.
 */

export type TelemetryEvent =
  | { type: "web-vital"; name: string; value: number; rating?: string }
  | { type: "error"; message: string; source: "window" | "unhandledrejection" }
  | { type: "api-failure"; endpoint: string; status: number; kind: string }
  | { type: "route"; path: string };

export interface EnrichedEvent {
  event: TelemetryEvent;
  ts: number;
  route: string;
  session: string;
}

type Sink = (event: EnrichedEvent) => void;

let injectedSink: Sink | null = null;
let sessionId: string | null = null;

/** Reduce a request path to its leading segment so ids never leak (e.g.
 *  "/documents/abc123/versions" → "/documents"). */
export function toEndpoint(path: string): string {
  const seg = path.split("?")[0].split("/").filter(Boolean)[0];
  return seg ? `/${seg}` : "/";
}

function getSession(): string {
  if (sessionId) return sessionId;
  try {
    sessionId =
      typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `s-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  } catch {
    sessionId = `s-${Date.now()}`;
  }
  return sessionId;
}

function currentRoute(): string {
  if (typeof window === "undefined") return "";
  return window.location.pathname;
}

function defaultSink(enriched: EnrichedEvent): void {
  if (typeof window === "undefined") return;
  if (env.telemetryUrl) {
    try {
      navigator.sendBeacon(env.telemetryUrl, JSON.stringify(enriched));
      return;
    } catch {
      /* beacon unavailable — fall through */
    }
  }
  if (env.environment === "development") {
    // eslint-disable-next-line no-console
    console.debug("[telemetry]", enriched.event.type, enriched.event);
  }
  // No endpoint + not dev → deliberately no-op. We don't fabricate a sink.
}

/** Override the sink (tests, or a future real telemetry integration). */
export function setTelemetrySink(sink: Sink | null): void {
  injectedSink = sink;
}

export function report(event: TelemetryEvent): void {
  const enriched: EnrichedEvent = {
    event,
    ts: Date.now(),
    route: currentRoute(),
    session: getSession(),
  };
  (injectedSink ?? defaultSink)(enriched);
}
