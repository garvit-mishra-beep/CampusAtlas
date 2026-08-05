/**
 * Typed API errors. The backend returns a consistent error envelope
 * (`{ error: { code, message } }` / FastAPI `detail`); we normalise it so the UI
 * can show cause + recovery (UX Guidelines §7), and so callers can branch on
 * `status` / `code` rather than string-matching.
 */

export type ApiErrorKind =
  | "unauthorized" // 401 — no/invalid actor
  | "forbidden" // 403 — role/tenant/flag boundary
  | "not-found" // 404
  | "unavailable" // 503 — generation disabled/unconfigured
  | "validation" // 422 — bad request shape
  | "server" // 5xx
  | "network" // fetch failed / offline
  | "timeout" // aborted by timeout
  | "unknown";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly kind: ApiErrorKind;
  readonly details?: unknown;

  constructor(params: {
    message: string;
    status: number;
    code?: string;
    kind: ApiErrorKind;
    details?: unknown;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code ?? params.kind;
    this.kind = params.kind;
    this.details = params.details;
  }

  /** Whether a retry could plausibly succeed (transient). */
  get retriable(): boolean {
    return this.kind === "network" || this.kind === "timeout" || this.kind === "server";
  }
}

export function kindForStatus(status: number): ApiErrorKind {
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 404) return "not-found";
  if (status === 422) return "validation";
  if (status === 503) return "unavailable";
  if (status >= 500) return "server";
  return "unknown";
}

/** Extract a human message from the backend's various error shapes. */
export function messageFromBody(body: unknown, fallback: string): string {
  if (body && typeof body === "object") {
    const b = body as Record<string, unknown>;
    if (typeof b.detail === "string") return b.detail;
    if (b.error && typeof b.error === "object") {
      const e = b.error as Record<string, unknown>;
      if (typeof e.message === "string") return e.message;
    }
    if (typeof b.message === "string") return b.message;
  }
  return fallback;
}
