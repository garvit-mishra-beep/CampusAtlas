"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { useReportWebVitals } from "next/web-vitals";
import { report } from "@/lib/observability/reporter";

/**
 * Observability — mounts the client-side reporters app-wide. Renders nothing.
 * Web Vitals come from Next's built-in hook (no extra dependency); errors and
 * route transitions are captured with plain listeners. All PII scrubbing happens
 * in the reporter.
 */
export function Observability() {
  useReportWebVitals((metric) => {
    report({
      type: "web-vital",
      name: metric.name,
      value: Math.round(metric.value * 1000) / 1000,
      rating: metric.rating,
    });
  });

  const pathname = usePathname();
  useEffect(() => {
    report({ type: "route", path: pathname });
  }, [pathname]);

  useEffect(() => {
    const onError = (e: ErrorEvent) => report({ type: "error", message: e.message, source: "window" });
    const onRejection = (e: PromiseRejectionEvent) => {
      const reason = e.reason as { message?: string } | undefined;
      report({
        type: "error",
        message: String(reason?.message ?? e.reason ?? "Unhandled rejection"),
        source: "unhandledrejection",
      });
    };
    window.addEventListener("error", onError);
    window.addEventListener("unhandledrejection", onRejection);
    return () => {
      window.removeEventListener("error", onError);
      window.removeEventListener("unhandledrejection", onRejection);
    };
  }, []);

  return null;
}
