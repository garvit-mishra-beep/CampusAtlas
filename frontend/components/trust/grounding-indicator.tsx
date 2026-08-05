import { formatPercent, groundingLabel } from "@/lib/utils/format";
import { cn } from "@/lib/utils/cn";

/**
 * GroundingIndicator — shows how much of an answer is supported by retrieved
 * sources. This is a FACT derived from citation verification (grounding coverage),
 * NOT a fabricated confidence score, and it is deliberately not labelled
 * "confidence" anywhere (UX Guidelines §13). The numeric value is always visible
 * as text (never encoded in colour/width alone).
 */
export function GroundingIndicator({
  score,
  className,
  showBar = true,
}: {
  score: number;
  className?: string;
  showBar?: boolean;
}) {
  const clamped = Math.max(0, Math.min(1, score));
  const label = groundingLabel(clamped);
  const tone =
    label === "complete"
      ? "text-status-active"
      : label === "partial"
        ? "text-status-superseded"
        : "text-status-retired";

  return (
    <div
      className={cn("flex items-center gap-2", className)}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(clamped * 100)}
      aria-label={`Grounding coverage ${formatPercent(clamped)} (${label})`}
    >
      {showBar ? (
        <span className="h-1.5 w-16 overflow-hidden rounded-full bg-surface-sunken" aria-hidden>
          <span
            className={cn(
              "block h-full rounded-full",
              label === "complete" && "bg-status-active",
              label === "partial" && "bg-status-superseded",
              label === "unsupported" && "bg-status-retired",
            )}
            style={{ width: `${clamped * 100}%` }}
          />
        </span>
      ) : null}
      <span className={cn("font-mono text-xs font-medium", tone)}>
        {formatPercent(clamped)} grounded
      </span>
    </div>
  );
}
