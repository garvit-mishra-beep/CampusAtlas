import type { Grounding } from "@/lib/domain/types";
import { cn } from "@/lib/utils/cn";

/**
 * GroundingMarker — wraps a claim span and distinguishes fully-supported prose (a
 * quiet hairline underline) from low-support prose (a visible amber seam). We
 * would rather show a visible seam than a seamless fabrication. Status is conveyed
 * with an aria-label, never colour alone (PRD §10.3).
 */
const LABEL: Record<Grounding, string> = {
  supported: "supported by sources",
  partial: "partially supported",
  unsupported: "not supported by a governed source",
};

export function GroundingMarker({
  grounding,
  children,
  className,
}: {
  grounding: Grounding;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      data-grounding={grounding}
      aria-label={grounding === "supported" ? undefined : LABEL[grounding]}
      className={cn(
        "underline decoration-1 underline-offset-4",
        grounding === "supported" && "decoration-[var(--color-grounded)]",
        grounding === "partial" && "decoration-[var(--color-ungrounded)] decoration-dashed",
        grounding === "unsupported" && "decoration-[var(--color-ungrounded)] decoration-wavy",
        className,
      )}
    >
      {children}
    </span>
  );
}
