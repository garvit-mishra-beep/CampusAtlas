"use client";

import { RotateCcw } from "lucide-react";

/**
 * Last-resort boundary for errors thrown in the root layout itself. It must render
 * its own <html>/<body> because the normal shell has failed. Kept minimal and
 * self-contained (no providers, no tokens guaranteed) but still calm and actionable.
 */
export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en">
      <body
        style={{
          minHeight: "100dvh",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: "1rem",
          padding: "1.5rem",
          textAlign: "center",
          fontFamily: "system-ui, sans-serif",
          background: "#fcfcfb",
          color: "#111418",
        }}
      >
        <h1 style={{ fontSize: "1.5rem", fontWeight: 600 }}>CampusAtlas couldn&apos;t start</h1>
        <p style={{ color: "#475569", maxWidth: "28rem" }}>
          An unexpected error stopped the application from loading. Reloading usually resolves it.
        </p>
        <button
          type="button"
          onClick={reset}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "0.5rem",
            minHeight: "2.75rem",
            padding: "0 1rem",
            borderRadius: "4px",
            border: "none",
            background: "#2563eb",
            color: "#fff",
            cursor: "pointer",
          }}
        >
          <RotateCcw size={16} aria-hidden />
          Reload
        </button>
        {error.digest ? (
          <p style={{ fontFamily: "monospace", fontSize: "0.75rem", color: "#64748b" }}>
            Reference: {error.digest}
          </p>
        ) : null}
      </body>
    </html>
  );
}
