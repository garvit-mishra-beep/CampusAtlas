"use client";

import { RotateCcw, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils/cn";

/**
 * ErrorState — inline recoverable failure. States what happened + offers a real
 * recovery (retry), never a bare "something went wrong" (UX Guidelines §7). Does
 * not destroy surrounding context; the caller keeps any partial results visible.
 */
export function ErrorState({
  title = "This didn't load",
  description = "Something interrupted this. You can try again.",
  onRetry,
  reference,
  className,
}: {
  title?: string;
  description?: string;
  onRetry?: () => void;
  reference?: string;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-[var(--radius-lg)] border border-line bg-surface px-6 py-10 text-center",
        className,
      )}
    >
      <span className="flex size-11 items-center justify-center rounded-full bg-danger-bg text-danger">
        <TriangleAlert className="size-5" aria-hidden />
      </span>
      <h3 className="font-record text-h3 font-semibold text-fg">{title}</h3>
      <p className="measure text-sm text-fg-muted">{description}</p>
      {onRetry ? (
        <Button variant="secondary" size="sm" onClick={onRetry} className="mt-1">
          <RotateCcw className="size-4" aria-hidden />
          Try again
        </Button>
      ) : null}
      {reference ? <p className="font-mono text-xs text-fg-subtle">Reference: {reference}</p> : null}
    </div>
  );
}
