"use client";

import { useEffect } from "react";
import { RotateCcw } from "lucide-react";

/**
 * Route-level error boundary. States what happened and offers a real recovery
 * (retry) — never a bare "something went wrong" (UX Guidelines §7). The digest is
 * shown quietly so a user can quote it to support without it dominating the page.
 */
export default function RouteError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Surface for observability; real telemetry wiring lands with the app shell.
    console.error(error);
  }, [error]);

  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 px-6 text-center"
    >
      <h1 className="font-record text-h2 text-fg">This didn&apos;t load</h1>
      <p className="text-body text-fg-muted">
        Something interrupted the page. Your place is preserved — you can try again.
      </p>
      <button
        type="button"
        onClick={reset}
        className="inline-flex min-h-11 items-center gap-2 rounded-[var(--radius-sm)] bg-accent px-4 text-sm font-medium text-fg-on-accent transition-colors hover:bg-accent-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
      >
        <RotateCcw className="size-4" aria-hidden />
        Try again
      </button>
      {error.digest ? (
        <p className="font-mono text-xs text-fg-subtle">Reference: {error.digest}</p>
      ) : null}
    </main>
  );
}
