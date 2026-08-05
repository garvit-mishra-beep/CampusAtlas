import { CalendarClock } from "lucide-react";
import { asOf } from "@/lib/utils/format";
import { cn } from "@/lib/utils/cn";

/**
 * AsOfStamp — "Current as of {date}". Because institutional truth is temporal,
 * currency is as fundamental as content. When a newer version exists (a returning
 * answer whose source has since changed) the stamp flags it so the reader knows
 * the ground shifted (PRD §12).
 */
export function AsOfStamp({
  date,
  newerAvailable,
  className,
}: {
  date: string | null;
  newerAvailable?: boolean;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1 font-mono text-xs text-fg-subtle", className)}>
      <CalendarClock className="size-3" aria-hidden />
      {asOf(date)}
      {newerAvailable ? (
        <span className="ml-1 inline-flex items-center gap-1 text-warning">
          <span aria-hidden>·</span> newer version exists
        </span>
      ) : null}
    </span>
  );
}
