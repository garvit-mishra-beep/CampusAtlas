import { Layers } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * EvidenceBadge — a compact, non-interactive summary of how many sources back an
 * answer (e.g. in an answer header or a history row). Distinct from the
 * interactive per-claim CitationChip.
 */
export function EvidenceBadge({ count, className }: { count: number; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[var(--radius-sm)] bg-surface-sunken px-1.5 py-0.5 text-xs font-medium text-fg-muted",
        className,
      )}
    >
      <Layers className="size-3" aria-hidden />
      {count} {count === 1 ? "source" : "sources"}
    </span>
  );
}
