import { cn } from "@/lib/utils/cn";

/**
 * Skeleton — a shape-matched loading placeholder. Reserve the same space the real
 * content will occupy so nothing reflows when it arrives (CLS discipline).
 * Decorative to assistive tech; the region announces loading via aria-busy.
 */
export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cn("animate-pulse rounded-[var(--radius-sm)] bg-surface-hover", className)}
      {...props}
    />
  );
}
