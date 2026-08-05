"use client";

import { Quote } from "lucide-react";
import type { SourceView } from "@/lib/domain/types";
import { SourceCard } from "@/components/trust/source-card";
import { EmptyState } from "@/components/feedback/empty-state";
import { useBindingStore } from "@/lib/stores/binding-store";
import { cn } from "@/lib/utils/cn";

/**
 * EvidenceRail — the persistent source column, co-present with the answer so
 * verifying costs less than doubting. Each card is bound to the focused citation
 * marker (and hovering a card lights its markers) via the binding bus. On mobile
 * this content is placed inside a peel-up Sheet by the page.
 */
export function EvidenceRail({
  sources,
  onOpenSource,
  className,
}: {
  sources: SourceView[];
  onOpenSource?: (sourceId: string) => void;
  className?: string;
}) {
  const focusedSourceId = useBindingStore((s) => s.focusedSourceId);
  const focusSource = useBindingStore((s) => s.focusSource);

  return (
    <aside aria-label="Sources" className={cn("flex flex-col gap-3", className)}>
      <h2 className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-fg-subtle">
        <Quote className="size-3.5" aria-hidden />
        {sources.length} {sources.length === 1 ? "source" : "sources"}
      </h2>

      {sources.length === 0 ? (
        <EmptyState title="No sources cited" description="This answer did not cite governed sources." />
      ) : (
        <ul className="flex flex-col gap-3">
          {sources.map((source, i) => (
            <li key={source.id} id={`source-${source.id}`}>
              <SourceCard
                source={source}
                index={i + 1}
                bound={focusedSourceId === source.id}
                onFocus={() => focusSource(source.id)}
                onBlur={() => focusSource(null)}
                onOpenInContext={onOpenSource ? () => onOpenSource(source.id) : undefined}
              />
            </li>
          ))}
        </ul>
      )}
    </aside>
  );
}
