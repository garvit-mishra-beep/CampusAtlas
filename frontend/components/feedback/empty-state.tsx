import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * EmptyState — teaches the next action; never a bare void (UX Guidelines §15).
 * A monoline icon on the ledger grid, a plain-voice message, and an optional
 * primary action. Framed positively where an empty state is a *good* state.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
}: {
  icon?: LucideIcon;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-[var(--radius-lg)] border border-dashed border-line px-6 py-12 text-center",
        className,
      )}
    >
      {Icon ? (
        <span className="flex size-11 items-center justify-center rounded-full bg-surface-sunken text-fg-subtle">
          <Icon className="size-5" aria-hidden />
        </span>
      ) : null}
      <h3 className="font-record text-h3 font-semibold text-fg">{title}</h3>
      {description ? <p className="measure text-sm text-fg-muted">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}
