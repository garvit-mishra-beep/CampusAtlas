import { cn } from "@/lib/utils/cn";

/**
 * Kbd — a keyboard-key hint (e.g. ⌘K). Rendered in the Data mono so shortcuts read
 * as exact tokens. Used in the command bar, menus, and the shortcuts overlay.
 */
export function Kbd({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <kbd
      className={cn(
        "inline-flex min-w-5 items-center justify-center rounded-[var(--radius-sm)] border border-line bg-surface-sunken px-1.5 py-0.5 font-mono text-[0.7rem] leading-none text-fg-subtle",
        className,
      )}
    >
      {children}
    </kbd>
  );
}
