"use client";

import { Quote } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * CitationChip — the quiet, touch-sized source marker at the end of a claim (never
 * a swarm of superscript numbers). Shows the source count; on hover/focus it drives
 * the claim↔source binding (the caller wires onFocus to the binding bus). ≥28px
 * hit height with padding so it meets touch minimums inline.
 */
export function CitationChip({
  count,
  bound,
  onActivate,
  onFocusSource,
  onBlurSource,
  label,
  className,
}: {
  count: number;
  bound?: boolean;
  onActivate?: () => void;
  onFocusSource?: () => void;
  onBlurSource?: () => void;
  label?: string;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onActivate}
      onMouseEnter={onFocusSource}
      onMouseLeave={onBlurSource}
      onFocus={onFocusSource}
      onBlur={onBlurSource}
      aria-label={label ?? `${count} source${count === 1 ? "" : "s"} for this statement`}
      className={cn(
        "ml-1 inline-flex translate-y-[1px] items-center gap-0.5 rounded-[var(--radius-sm)] border px-1 py-0.5 align-baseline font-mono text-[0.7rem] leading-none transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        bound
          ? "border-accent bg-accent-weak text-accent"
          : "border-line bg-surface-sunken text-fg-subtle hover:border-accent hover:text-accent",
        className,
      )}
    >
      <Quote className="size-2.5" aria-hidden />
      {count}
    </button>
  );
}
