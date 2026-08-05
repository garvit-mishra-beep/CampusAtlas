"use client";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * Sheet (drawer) — contextual depth without leaving the page (show-the-work,
 * version timeline, the mobile Evidence Rail). Slides from the edge, focus-trapped,
 * Escape/overlay/close dismiss. Same Radix Dialog engine as Dialog, different
 * container. Sides supported: right (default) and bottom (mobile peel-up).
 */
export const Sheet = DialogPrimitive.Root;
export const SheetTrigger = DialogPrimitive.Trigger;
export const SheetClose = DialogPrimitive.Close;

export function SheetContent({
  className,
  children,
  side = "right",
  ...props
}: React.ComponentProps<typeof DialogPrimitive.Content> & { side?: "right" | "bottom" }) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="ca-overlay fixed inset-0 z-[60] bg-[var(--color-scrim)]" />
      <DialogPrimitive.Content
        className={cn(
          "ca-sheet fixed z-[60] flex flex-col border-line bg-surface shadow-2xl focus:outline-none",
          side === "right" &&
            "inset-y-0 right-0 h-dvh w-[calc(100vw-3rem)] max-w-[420px] border-l",
          side === "bottom" && "inset-x-0 bottom-0 max-h-[85dvh] w-full rounded-t-[var(--radius-xl)] border-t",
          className,
        )}
        {...props}
      >
        <DialogPrimitive.Close
          className="absolute right-4 top-4 inline-flex size-8 items-center justify-center rounded-[var(--radius-sm)] text-fg-subtle transition-colors hover:bg-surface-hover hover:text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          aria-label="Close"
        >
          <X className="size-4" aria-hidden />
        </DialogPrimitive.Close>
        {children}
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

export function SheetHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("border-b border-line p-5 pr-12", className)} {...props} />
  );
}

export function SheetTitle({ className, ...props }: React.ComponentProps<typeof DialogPrimitive.Title>) {
  return (
    <DialogPrimitive.Title
      className={cn("font-record text-h3 font-semibold text-fg", className)}
      {...props}
    />
  );
}

export function SheetBody({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex-1 overflow-y-auto p-5", className)} {...props} />;
}
