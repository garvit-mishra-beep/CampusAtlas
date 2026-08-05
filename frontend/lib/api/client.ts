import { API_V1_BASE_URL } from "@/lib/config/env";
import { getActorToken } from "@/lib/auth/actor-token";
import { ApiError, kindForStatus, messageFromBody } from "@/lib/api/errors";
import { report, toEndpoint } from "@/lib/observability/reporter";

/**
 * The single typed HTTP client for the CampusAtlas API. Every request:
 *  - is prefixed with the versioned base URL (components never hardcode URLs),
 *  - carries the current actor via `X-Actor-Id` (the documented auth stand-in),
 *  - normalises failures into `ApiError` (cause + recovery, branchable),
 *  - supports cancellation via `AbortSignal` and a default timeout.
 *
 * Client-side validation is a courtesy, never a security control — the server
 * re-authorises every call regardless of what the client sent.
 */

const DEFAULT_TIMEOUT_MS = 30_000;

export interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  headers?: Record<string, string>;
}

function buildHeaders(extra?: Record<string, string>): Headers {
  const headers = new Headers({ "Content-Type": "application/json", ...extra });
  const actor = getActorToken();
  if (actor) headers.set("X-Actor-Id", actor);
  return headers;
}

function withTimeout(signal: AbortSignal | undefined, timeoutMs: number): {
  signal: AbortSignal;
  cleanup: () => void;
} {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException("timeout", "TimeoutError")), timeoutMs);
  if (signal) {
    if (signal.aborted) controller.abort(signal.reason);
    else signal.addEventListener("abort", () => controller.abort(signal.reason), { once: true });
  }
  return { signal: controller.signal, cleanup: () => clearTimeout(timer) };
}

async function parse<T>(res: Response): Promise<T> {
  const text = await res.text();
  const body = text ? safeJson(text) : null;
  if (!res.ok) {
    throw new ApiError({
      status: res.status,
      kind: kindForStatus(res.status),
      code: extractCode(body),
      message: messageFromBody(body, res.statusText || "Request failed"),
      details: body,
    });
  }
  return (body as T) ?? (undefined as T);
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return { message: text };
  }
}

function extractCode(body: unknown): string | undefined {
  if (body && typeof body === "object") {
    const e = (body as Record<string, unknown>).error;
    if (e && typeof e === "object" && typeof (e as Record<string, unknown>).code === "string") {
      return (e as Record<string, unknown>).code as string;
    }
  }
  return undefined;
}

async function request<T>(
  method: string,
  path: string,
  json: unknown | undefined,
  opts: RequestOptions = {},
): Promise<T> {
  const { signal, cleanup } = withTimeout(opts.signal, opts.timeoutMs ?? DEFAULT_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_V1_BASE_URL}${path}`, {
      method,
      headers: buildHeaders(opts.headers),
      body: json === undefined ? undefined : JSON.stringify(json),
      signal,
      credentials: "same-origin",
    });
    return await parse<T>(res);
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err; // caller-initiated cancellation — not a failure; don't report
    }
    const apiErr =
      err instanceof ApiError
        ? err
        : err instanceof DOMException && err.name === "TimeoutError"
          ? new ApiError({ status: 0, kind: "timeout", message: "The request timed out." })
          : new ApiError({
              status: 0,
              kind: "network",
              message: "Couldn't reach CampusAtlas. Check your connection.",
            });
    report({ type: "api-failure", endpoint: toEndpoint(path), status: apiErr.status, kind: apiErr.kind });
    throw apiErr;
  } finally {
    cleanup();
  }
}

export const api = {
  get: <T>(path: string, opts?: RequestOptions) => request<T>("GET", path, undefined, opts),
  post: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>("POST", path, body, opts),
  patch: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>("PATCH", path, body, opts),
  del: <T>(path: string, opts?: RequestOptions) => request<T>("DELETE", path, undefined, opts),
};

/**
 * Stream a text/plain response line-by-line (used by /chat/stream). Yields raw
 * decoded chunks as they arrive; presentation treats this as answer *composition*,
 * never a typewriter performance (UX Guidelines §6).
 */
export async function* streamText(
  path: string,
  body: unknown,
  opts: RequestOptions = {},
): AsyncGenerator<string> {
  const res = await fetch(`${API_V1_BASE_URL}${path}`, {
    method: "POST",
    headers: buildHeaders(opts.headers),
    body: JSON.stringify(body),
    signal: opts.signal,
    credentials: "same-origin",
  });
  if (!res.ok || !res.body) {
    await parse(res); // throws a normalised ApiError
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      if (chunk) yield chunk;
    }
  } finally {
    reader.releaseLock();
  }
}
