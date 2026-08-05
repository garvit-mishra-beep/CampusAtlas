"use client";

import { ArrowUpRight } from "lucide-react";
import type { SourceView } from "@/lib/domain/types";
import { LifecycleChip } from "@/components/trust/lifecycle-chip";
import { AsOfStamp } from "@/components/trust/as-of-stamp";
import { cn } from "@/lib/utils/cn";

/**
 * SourceCard — the hero of verification. Answers the four questions at a glance:
 * what document, is it authoritative now, how current, and what exactly it says
 * (PRD §11). The `bound` state (linked to the focused claim) shows a 2px accent
 * left-rule — the "you are here" ledger line. Hovering the card drives the
 * source→claim side of the binding via onFocus.
 */
export function SourceCard({
  source,
  bound,
  index,
  onFocus,
  onBlur,
  onOpenInContext,
  className,
}: {
  source: SourceView;
  bound?: boolean;
  index?: number;
  onFocus?: () => void;
  onBlur?: () => void;
  onOpenInContext?: () => void;
  className?: string;
}) {
  const heading = source.sectionHeading ?? source.headingPath.at(-1) ?? "Passage";
  const pages =
    source.pageStart != null
      ? `p.${source.pageStart}${source.pageEnd && source.pageEnd !== source.pageStart ? `–${source.pageEnd}` : ""}`
      : null;

  return (
    <article
      onMouseEnter={onFocus}
      onMouseLeave={onBlur}
      className={cn(
        "rounded-[var(--radius-md)] border bg-surface p-4 transition-colors",
        bound ? "border-l-2 border-l-accent border-line bg-accent-weak/30" : "border-line",
        className,
      )}
    >
      <header className="mb-2 flex items-start justify-between gap-2">
        <div className="flex items-baseline gap-1.5">
          {index != null ? (
            <span className="font-mono text-xs text-fg-subtle">{index}.</span>
          ) : null}
          <h4 className="text-sm font-medium text-fg">{source.documentTitle}</h4>
        </div>
        {source.lifecycle ? <LifecycleChip status={source.lifecycle} /> : null}
      </header>

      <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-1">
        {source.asOf ? <AsOfStamp date={source.asOf} /> : null}
        <span className="font-mono text-xs text-fg-subtle">
          {heading}
          {pages ? ` · ${pages}` : ""}
          {source.versionNumber != null ? ` · v${source.versionNumber}` : ""}
        </span>
      </div>

      {source.passage ? (
        <p className="font-record text-[0.95rem] leading-relaxed text-fg">{source.passage}</p>
      ) : null}

      {onOpenInContext ? (
        <button
          type="button"
          onClick={onOpenInContext}
          className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-accent transition-colors hover:text-accent-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          Open in context
          <ArrowUpRight className="size-3.5" aria-hidden />
        </button>
      ) : null}
    </article>
  );
}
