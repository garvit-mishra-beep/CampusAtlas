"use client";

import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { cn } from "@/lib/utils/cn";

/**
 * Tooltip — a brief hint on hover/focus. Content is keyboard-reachable (Radix
 * shows it on focus, not just hover). Never the only way to reach information.
 * Wrap the app once in <TooltipProvider>.
 */
export const TooltipProvider = TooltipPrimitive.Provider;
export const Tooltip = TooltipPrimitive.Root;
export const TooltipTrigger = TooltipPrimitive.Trigger;

export function TooltipContent({
  className,
  sideOffset = 6,
  ...props
}: React.ComponentProps<typeof TooltipPrimitive.Content>) {
  return (
    <TooltipPrimitive.Portal>
      <TooltipPrimitive.Content
        sideOffset={sideOffset}
        className={cn(
          "ca-dialog z-[100] max-w-xs rounded-[var(--radius-sm)] border border-line bg-fg px-2 py-1 text-xs text-page shadow-md",
          className,
        )}
        {...props}
      />
    </TooltipPrimitive.Portal>
  );
}
